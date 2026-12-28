#
# Copyright (c) 2023 Project CHIP Authors
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
# http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.
#
import json as jsonlib
import re
import shutil
import textwrap
from collections import defaultdict
from typing import Any, Dict, List, Optional, Tuple

import click
import yaml

from th_cli.api_lib_autogen.api_client import SyncApis
from th_cli.api_lib_autogen.exceptions import UnexpectedResponse, describe_error
from th_cli.client import get_client
from th_cli.colorize import (
    HierarchyEnum,
    TextTypeEnum,
    color_config,
    colorize_cmd_help,
    colorize_error,
    colorize_header,
    colorize_help,
    colorize_warning,
)
from th_cli.exceptions import CLIError, backend_hint_for, handle_api_error
from th_cli.utils import __json_string

# Constants
COLUMN_WIDTH = 23  # Fixed width for test ID columns with proper spacing


def _format_test_ids_line(test_ids: List[str]) -> str:
    """Format a list of test IDs into a padded, columnar line with 4 elements per line."""
    line_parts = []

    for j, test_id in enumerate(test_ids):
        if j < len(test_ids) - 1:  # Not the last element in the line
            # Pad to COLUMN_WIDTH for uniform spacing
            if len(test_id) > COLUMN_WIDTH:
                # If the ID is too long, truncate
                padded = test_id[:COLUMN_WIDTH]
            else:
                padded = test_id.ljust(COLUMN_WIDTH)
            line_parts.append(padded)
        else:
            # Last element doesn't need padding
            line_parts.append(test_id)

    # Join with minimal spacing
    return "  ".join(line_parts)


@click.command(
    short_help=colorize_help("List all available test cases"),
    help=colorize_cmd_help("available_tests", "Get a list of the available test cases"),
)
@click.option(
    "--json",
    is_flag=True,
    default=False,
    help=colorize_help("Print JSON response for more details"),
)
@click.option(
    "--compact",
    is_flag=True,
    default=False,
    help=colorize_help("Show test IDs only, 4 per line"),
)
@click.option(
    "--cluster",
    type=str,
    required=False,
    help=colorize_help("Filter by cluster name (e.g., ACE, CADMIN, CC)"),
)
@click.option(
    "--group-by-cluster",
    is_flag=True,
    default=False,
    help=colorize_help("Group test cases by cluster, 4 per line"),
)
@click.option(
    "--tests-list",
    "-t",
    type=str,
    required=False,
    help=colorize_help(
        "Only these test cases, as a comma-separated list. For example: TC-ACE-1.1,TC_ACE_1_3. "
        "Same format as run-tests; combine with --parameters to see their parameters"
    ),
)
@click.option(
    "--show-example",
    is_flag=True,
    default=False,
    help=colorize_help(
        "With --parameters, also show an example of the project config (test_parameters) that sets the "
        "parameters listed"
    ),
)
@click.option(
    "--parameters",
    is_flag=True,
    default=False,
    help=colorize_help(
        "Show the parameters (name, type and default) of the test cases that accept any; "
        "combine with --cluster to narrow the list"
    ),
)
def available_tests(
    json: bool = False,
    compact: bool = False,
    cluster: Optional[str] = None,
    group_by_cluster: bool = False,
    tests_list: Optional[str] = None,
    show_example: bool = False,
    parameters: bool = False,
) -> None:
    """Get a list of the available test cases"""
    if json and (parameters or show_example or tests_list is not None):
        raise CLIError("--json cannot be combined with --parameters, --show-example or --tests-list")
    if tests_list is not None and not _split_test_ids(tests_list):
        raise CLIError("--tests-list contains no test case IDs")

    client = None
    try:
        client = get_client()
        sync_apis: SyncApis = SyncApis(client)
        test_collections = sync_apis.test_collections_api.read_test_collections_api_v1_test_collections__get()

        if test_collections is None:
            raise CLIError("Server did not return test_collection")

        # Check if any custom formatting options are used
        parameters = parameters or show_example  # the example is part of the parameters view
        has_custom_formatting = compact or cluster or group_by_cluster or parameters or tests_list

        if has_custom_formatting:
            test_cases = _extract_test_cases(test_collections)

            # Filter by cluster if specified
            if cluster:
                test_cases = _filter_by_cluster(test_cases, cluster)

            # Filter by test IDs if specified
            unmatched_ids: List[str] = []
            if tests_list:
                test_cases, unmatched_ids = _filter_by_test_ids(test_cases, tests_list)
                if not test_cases:
                    raise CLIError(f"No matching test case found for: {', '.join(unmatched_ids)}")

            # Generate content based on formatting option
            if parameters:
                content_lines = _generate_parameters(
                    test_cases,
                    cluster,
                    selected_by_id=bool(tests_list),
                    unmatched_ids=unmatched_ids,
                    show_example=show_example,
                )
            elif tests_list and not (group_by_cluster or compact or cluster):
                content_lines = _generate_detailed_info(test_cases, "Selected Test Cases")
            elif group_by_cluster:
                content_lines = _generate_grouped_by_cluster(test_cases)
            elif compact:
                content_lines = _generate_compact(test_cases)
            elif cluster:
                # When filtering by cluster, show detailed information
                content_lines = _generate_detailed_cluster_info(test_cases, cluster)

            if unmatched_ids and not parameters:  # the parameters view shows it with its own notices
                content_lines = [
                    colorize_warning(f"No matching test case found for: {', '.join(unmatched_ids)}"),
                    "",
                ] + content_lines

            content = "\n".join(content_lines)
            if (parameters or tests_list) and _fits_on_screen(content):
                # Short results are printed directly: a pager can clear them from the screen on exit
                click.echo(content)
            else:
                # Display with Click's echo_via_pager
                click.echo_via_pager(content)
        else:
            # Original behavior - full output (YAML or JSON) with pagination
            if json:
                content = __json_string(test_collections)
            else:
                yaml_dump = yaml.dump(yaml.load(__json_string(test_collections), Loader=yaml.FullLoader))
                # Don't use colorize_dump since echo_via_pager strips colors anyway
                content = yaml_dump

            # Display with Click's echo_via_pager for pagination
            click.echo_via_pager(content)
    except CLIError:
        raise  # Re-raise CLI Errors as-is
    except UnexpectedResponse as e:
        handle_api_error(e, "get available tests")
    except Exception as e:
        raise CLIError(
            f"Could not fetch the available tests: {describe_error(e)}. "
            "Please check if the API server is running and accessible."
            f"{backend_hint_for(e)}"
        )
    finally:
        if client:
            client.close()


def _generate_compact(test_cases: List[Dict[str, str]]) -> List[str]:
    """Generate test cases in compact format with only IDs, 4 per line with compact spacing."""
    if not test_cases:
        return []

    lines = []

    # Extract only the IDs
    test_ids = [test_case["id"] for test_case in test_cases]

    # Process in batches of 4
    for i in range(0, len(test_ids), 4):
        batch = test_ids[i : i + 4]
        lines.append(_format_test_ids_line(batch))

    return lines


def _generate_grouped_by_cluster(test_cases: List[Dict[str, str]]) -> List[str]:
    """Generate test cases grouped by cluster, 4 per line with only IDs and compact spacing."""
    lines = []

    # Group by cluster
    clusters = defaultdict(list)
    for test_case in test_cases:
        clusters[test_case["cluster"]].append(test_case)

    # Generate lines for each cluster
    for cluster_name in sorted(clusters.keys()):
        lines.append(f"\n{cluster_name}:")
        lines.append("-" * (len(cluster_name) + 1))

        # Group tests in this cluster by 4 per line with compact spacing
        cluster_tests = sorted(clusters[cluster_name], key=lambda x: _natural_sort_key(x["id"]))
        for i in range(0, len(cluster_tests), 4):
            batch = cluster_tests[i : i + 4]
            test_ids_batch = [test_case["id"] for test_case in batch]

            # Add indentation to the formatted line
            lines.append("  " + _format_test_ids_line(test_ids_batch))

    return lines


def _fits_on_screen(content: str) -> bool:
    """True when the content leaves room for the prompt, so it needs no pager."""
    return content.count("\n") + 1 < shutil.get_terminal_size().lines


def _format_parameter_value(value: Any) -> str:
    """Show a parameter default as JSON (so strings are quoted), or "-" when there is none."""
    return "-" if value is None else jsonlib.dumps(value)


def _style(text: str, color: str, bold: bool = False) -> str:
    """Color the text, unless colors are disabled (TH_CLI_NO_COLOR). click.echo drops the colors
    when the output is not a terminal, so piped output stays plain."""
    return click.style(text, fg=color, bold=bold) if color_config.colors_enabled else text


def _label(text: str) -> str:
    return _style(text, color_config.get_text_color(TextTypeEnum.KEY.value), bold=True)


# SDK runner argument that passes a Python test parameter of each type, as NAME:VALUE
_TYPED_ARGUMENTS = {"bool": "bool-arg", "int": "int-arg", "float": "float-arg", "string": "string-arg"}


def _is_python_test(test_case: Dict[str, Any]) -> bool:
    """Python tests are in the collections named "... Python Tests", YAML tests in "... YAML Tests"."""
    return "python" in test_case["collection"].lower()


def _build_test_parameters(test_cases: List[Dict[str, Any]]) -> Tuple[Dict[str, Any], List[str], List[str], List[str]]:
    """Build the test_parameters of a project config that sets the parameters of these test cases.

    YAML parameters are keys of their own. Python parameters are passed to the SDK test runner through
    its typed arguments (e.g. "int-arg": "NAME:5 OTHER:7"). Returns the test_parameters, the names of the
    parameters that are not included, and the parameters that selected tests declare with different defaults
    (the first default is the one used).

    Not included: a parameter with no default to start from, a Python parameter whose type has no typed
    argument (json), and a Python value that is empty or has spaces, as the backend splits the value of a
    typed argument on spaces. Those that the test declares as required are named apart from the others,
    since the test fails without them.
    """
    # (typed argument or "", name) -> rendered default -> (test ID, value), in the order they were found
    found: Dict[Tuple[str, str], Dict[str, Tuple[str, Any]]] = {}
    not_included: List[str] = []
    required: List[str] = []

    for test_case in test_cases:
        python_test = _is_python_test(test_case)
        for parameter in test_case["parameters"]:
            name, default = parameter["name"], parameter["default"]
            if default is None:
                not_included.append(name)
                if parameter.get("required"):
                    required.append(name)
            elif not python_test:
                found.setdefault(("", name), {}).setdefault(jsonlib.dumps(default), (test_case["id"], default))
            else:
                flag = _TYPED_ARGUMENTS.get(parameter["type"] or "")
                value = str(default).lower() if isinstance(default, bool) else str(default)
                if flag is None or not value or any(char.isspace() for char in value):
                    not_included.append(name)
                    if parameter.get("required"):
                        required.append(name)
                else:
                    found.setdefault((flag, name), {}).setdefault(value, (test_case["id"], value))

    test_parameters: Dict[str, Any] = {}
    typed_pairs: Dict[str, List[str]] = {}
    conflicts: List[str] = []
    for (flag, name), defaults in found.items():
        _, first_value = next(iter(defaults.values()))
        if flag:
            typed_pairs.setdefault(flag, []).append(f"{name}:{first_value}")
        else:
            test_parameters[name] = first_value
        if len(defaults) > 1:
            shown = ", ".join(f"{test_id}={rendered}" for rendered, (test_id, _) in defaults.items())
            conflicts.append(f"{name} ({shown})")

    for flag, pairs in typed_pairs.items():
        test_parameters[flag] = " ".join(pairs)
    must_set = sorted(set(required))
    return test_parameters, sorted(set(not_included) - set(must_set)), must_set, conflicts


def _generate_test_parameters_snippet(test_cases: List[Dict[str, Any]]) -> List[str]:
    """Show how to set the parameters of these test cases in the project config."""
    test_parameters, not_included, must_set, conflicts = _build_test_parameters(test_cases)
    lines = [_label("Project config example") + " (test_parameters, with the defaults as values):"]
    if test_parameters:
        lines.extend(
            _style(line, color_config.get_text_color(TextTypeEnum.SUCCESS.value))
            for line in jsonlib.dumps({"test_parameters": test_parameters}, indent=2).splitlines()
        )
    if must_set:
        lines.append(
            colorize_error(
                f"Required, the test fails without them, set them yourself: {', '.join(must_set)}. "
                "A Python parameter is passed as NAME:<value> in the typed argument that matches its type."
            )
        )
    if not_included:
        lines.append(
            colorize_warning(
                f"Not included, set them yourself: {', '.join(not_included)}. A Python parameter is passed as "
                "NAME:<value> in the typed argument that matches its type (bool-arg, int-arg, float-arg, "
                "string-arg, hex-arg or json-arg). A Python value that is empty or has spaces cannot be given "
                "as shown, as the backend splits the value of a typed argument on spaces."
            )
        )
    if conflicts:
        lines.append(
            colorize_warning(
                f"Conflicting defaults, the first one is used: {'; '.join(conflicts)}. test_parameters has one "
                "value for all the tests, so choose the one you want."
            )
        )
    lines.append("test_parameters is one dictionary for the whole run, so tests that share a name share the value.")
    return lines


def _generate_parameters(
    test_cases: List[Dict[str, Any]],
    cluster: Optional[str] = None,
    selected_by_id: bool = False,
    unmatched_ids: Optional[List[str]] = None,
    show_example: bool = False,
) -> List[str]:
    """List the parameters of the test cases that accept any: name, type and default.

    When the test cases were picked by ID (selected_by_id), also name the ones that accept none, so a picked
    test is never silently missing from the output. That notice and the one for IDs that matched nothing
    (unmatched_ids) are printed together. With show_example, show how to set the parameters in the project
    config.
    """
    if test_cases and all(test_case["parameters"] is None for test_case in test_cases):
        raise CLIError(
            "The backend did not send the parameters of the test cases, so it cannot tell which tests accept "
            "parameters. Update the backend to a version that supports them."
        )
    with_parameters = [test_case for test_case in test_cases if test_case["parameters"]]
    without_parameters = [test_case["id"] for test_case in test_cases if test_case["parameters"] == []]
    scope = f" for cluster {cluster.upper()}" if cluster else ""

    notices: List[str] = []
    if unmatched_ids:
        notices.append(colorize_warning(f"No matching test case found for: {', '.join(unmatched_ids)}"))
    if selected_by_id and without_parameters:
        notices.append(colorize_warning(f"No parameters: {', '.join(without_parameters)}"))

    if not with_parameters:
        return notices or [colorize_warning(f"No test cases with parameters found{scope}.")]

    test_case_color = color_config.get_hierarchy_color(HierarchyEnum.TEST_CASE.value)
    suite_color = color_config.get_hierarchy_color(HierarchyEnum.TEST_SUITE.value)
    value_color = color_config.get_text_color(TextTypeEnum.SUCCESS.value)
    type_color = color_config.get_text_color(TextTypeEnum.WARNING.value)
    required_color = color_config.get_text_color(TextTypeEnum.ERROR.value)
    help_color = color_config.get_text_color(TextTypeEnum.HELP.value)

    title = "Test Case Parameters" + (f" - Cluster {cluster.upper()}" if cluster else "")
    lines: List[str] = [colorize_header(title), ""]
    for test_case in with_parameters:
        heading = _style(test_case["id"], test_case_color, bold=True)
        # The title is the same name as the ID for most tests (TC-ACE-1.1, or TC-ACE-2.1 for TC_ACE_2_1)
        if _normalize_test_id(test_case["title"]) != _normalize_test_id(test_case["id"]):
            heading += f"  {test_case['title']}"
        lines.append(heading)
        lines.append(f"  {_label('Collection:')} {test_case['collection']}")
        lines.append(f"  {_label('Suite:')}      {_style(test_case['suite'], suite_color)}")
        lines.append(f"  {_label('Parameters:')}")
        parameters = test_case["parameters"]
        name_width = max(len(parameter["name"]) for parameter in parameters)
        type_width = max(len(parameter["type"] or "-") for parameter in parameters)
        for parameter in parameters:
            # Pad before coloring: the color codes would throw the widths off
            name = _style(parameter["name"].ljust(name_width), "white", bold=True)
            type_ = _style((parameter["type"] or "-").ljust(type_width), type_color)
            default = _style(_format_parameter_value(parameter["default"]), value_color)
            required_mark = f"  {_style('required', required_color, bold=True)}" if parameter.get("required") else ""
            lines.append(f"    {name}  {type_}  default: {default}{required_mark}")
            if parameter.get("description"):
                # Under the name, indented past it, in the help color
                lines.append(f"      {_style(parameter['description'], help_color)}")
        lines.append("")

    lines.extend(notices)
    lines.append(_label(f"Test cases with parameters{scope}:") + f" {len(with_parameters)} of {len(test_cases)}")
    if show_example:
        lines.append("")
        lines.extend(_generate_test_parameters_snippet(with_parameters))
    return lines


def _generate_detailed_cluster_info(test_cases: List[Dict[str, str]], cluster_name: str) -> List[str]:
    """Generate detailed information for tests in a specific cluster."""
    if not test_cases:
        return [f"No test cases found for cluster: {cluster_name}"]

    return _generate_detailed_info(test_cases, f"Test Cases for Cluster: {cluster_name.upper()}")


def _generate_detailed_info(test_cases: List[Dict[str, str]], heading: str) -> List[str]:
    """Generate detailed information for a list of test cases, under a heading."""
    lines = []
    lines.append(heading)
    lines.append("=" * len(heading))
    lines.append("")

    for test_case in test_cases:
        lines.append(f"ID: {test_case['id']}")
        lines.append(f"Title: {test_case['title']}")
        if "description" in test_case and test_case["description"]:
            description = test_case["description"]
            description_lines = textwrap.wrap(
                description,
                width=80,
                initial_indent="Description: ",
                subsequent_indent="             ",
            )
            lines.extend(description_lines)
        lines.append(f"Collection: {test_case['collection']}")
        lines.append(f"Suite: {test_case['suite']}")
        lines.append("-" * 60)
        lines.append("")

    lines.append(f"Total test cases found: {len(test_cases)}")
    return lines


def _extract_test_cases(test_collections: Any) -> List[Dict[str, Any]]:
    test_cases = []

    # Navigate through the nested structure
    for collection_name, collection in test_collections.test_collections.items():
        for suite_name, suite in collection.test_suites.items():
            for test_case_id, test_case in suite.test_cases.items():
                test_info = {
                    "id": test_case.metadata.public_id,
                    "title": test_case.metadata.title,
                    "description": test_case.metadata.description if hasattr(test_case.metadata, "description") else "",
                    "collection": collection_name,
                    "suite": suite_name,
                    "cluster": _extract_cluster_from_test_id(test_case.metadata.public_id),
                    # None when the backend did not send the parameters, which is not the same as
                    # a test that takes none
                    "parameters": (
                        [
                            {
                                "name": parameter.name,
                                "type": parameter.type,
                                "default": parameter.default,
                                "description": parameter.description,
                                "required": parameter.required,
                            }
                            for parameter in test_case.parameters
                        ]
                        if "parameters" in test_case.model_fields_set and test_case.parameters is not None
                        else None
                    ),
                }
                test_cases.append(test_info)

    return sorted(test_cases, key=lambda x: _natural_sort_key(x["id"]))


def _natural_sort_key(test_id: str) -> Tuple[Tuple[Tuple[int, Any], ...], str]:
    """Sort key that orders test IDs by their numbers, so 1.2 comes before 1.10.

    The separators are ignored, so TC-ACE-1.1 and TC_ACE_1_1 sort together. The ID itself
    breaks ties.
    """
    tokens = re.findall(r"\d+|[A-Za-z]+", test_id)
    return tuple((0, int(t)) if t.isdigit() else (1, t.lower()) for t in tokens), test_id


def _normalize_test_id(test_id: str) -> str:
    """Normalize a test ID the way run-tests does: -, _ and . are equivalent, case is ignored."""
    return test_id.strip().replace("-", "_").replace(".", "_").upper()


def _split_test_ids(tests_list: str) -> List[str]:
    """The IDs in a comma-separated list, without blanks."""
    return [test_id.strip() for test_id in tests_list.split(",") if test_id.strip()]


def _filter_by_test_ids(test_cases: List[Dict[str, Any]], tests_list: str) -> Tuple[List[Dict[str, Any]], List[str]]:
    """Keep the test cases named in a comma-separated list. Also returns the IDs that matched nothing."""
    requested = {_normalize_test_id(test_id): test_id for test_id in _split_test_ids(tests_list)}
    matched = [tc for tc in test_cases if _normalize_test_id(tc["id"]) in requested]
    found = {_normalize_test_id(tc["id"]) for tc in matched}
    return matched, [original for key, original in requested.items() if key not in found]


def _extract_cluster_from_test_id(test_id: str) -> str:
    """Extract cluster name from test ID using regex patterns."""

    # Main regex pattern to handle all common test ID formats:
    # 1. TC-CLUSTER-X.Y (e.g., TC-ACE-1.1, TC-CADMIN-1.2)
    # 2. Test_TC_CLUSTER_X_Y (e.g., Test_TC_CC_1_1)
    # 3. TC_CLUSTER_X_Y (e.g., TC_WEBRTC_1_6, TC_AUDIO_1_6)
    # 4. TC_CLUSTER-X.Y (mixed format, e.g., TC_WEBRTC-1.2)
    # 5. TC_Mixed_Case_Clusters (e.g., TC_MCORE_FS_1_1, TC_WebRTCP_2_1)

    patterns = [
        # Pattern 1: TC-CLUSTER-numbers (dash separated)
        r"^TC-([A-Z]+)-[\d.]+",
        # Pattern 2: Test_TC_CLUSTER_numbers (underscore separated with Test_ prefix)
        r"^Test_TC_([A-Z]+)_[\d_]+",
        # Pattern 3: TC_CLUSTER-numbers (mixed underscore/dash format)
        # Special handling for clusters that end with TC or TCP (like WEBRTC, WEBRTCP)
        r"^TC_([A-Z]*TCP?)-[\d.]+",  # Matches clusters ending in TC or TCP first
        r"^TC_([A-Z]+)-[\d.]+",  # Then regular clusters with dash
        # Pattern 4: TC_CLUSTER_numbers (underscore separated)
        # Handle mixed case clusters (like WebRTCP, WebRTCR, MCORE_FS)
        r"^TC_([A-Za-z_]+?)_\d+",  # Mixed case clusters with underscores
    ]

    for pattern in patterns:
        match = re.match(pattern, test_id)
        if match:
            cluster = match.group(1)
            # Convert to uppercase and replace underscores if needed
            if "_" in cluster or any(c.islower() for c in cluster):
                # For mixed case or underscore clusters, convert appropriately
                cluster = cluster.upper().replace("_", "")
            return cluster

    # Final fallback: extract any sequence of uppercase letters
    match = re.search(r"([A-Z]{2,})", test_id)
    if match:
        return match.group(1)

    return "UNKNOWN"


def _filter_by_cluster(test_cases: List[Dict[str, Any]], cluster: str) -> List[Dict[str, Any]]:
    """Filter test cases by cluster name (case insensitive)."""
    cluster_upper = cluster.upper()
    return [tc for tc in test_cases if tc["cluster"].upper() == cluster_upper]
