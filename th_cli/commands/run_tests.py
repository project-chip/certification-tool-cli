#
# Copyright (c) 2025-2026 Project CHIP Authors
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
import asyncio
import copy
import datetime
import json
import socket as _socket
from typing import Any

import click
from click.shell_completion import CompletionItem

import th_cli.api_lib_autogen.models as m
import th_cli.test_run.camera.two_way_talk_handler as _twt_mod
import th_cli.test_run.logging as test_logging
from th_cli.api_lib_autogen.api_client import AsyncApis
from th_cli.api_lib_autogen.exceptions import UnexpectedResponse
from th_cli.async_cmd import async_cmd
from th_cli.client import get_client
from th_cli.colorize import (
    colorize_cmd_help,
    colorize_error,
    colorize_header,
    colorize_help,
    colorize_key_value,
    colorize_success,
    colorize_warning,
    italic,
    set_colors_enabled,
)
from th_cli.config import config as th_config
from th_cli.exceptions import CLIError, handle_api_error, unexpected_error
from th_cli.execution_time import build_execution_time_summary, format_execution_time_summary
from th_cli.test_run.camera.two_way_talk_handler import TwoWayTalkHandler
from th_cli.test_run.websocket import IncompleteTestRunError, TestRunSocket
from th_cli.utils import (
    DEFAULT_CLI_PROJECT_NAME,
    build_test_selection,
    convert_nested_to_dict,
    load_json_config,
    load_tc_params_mapping,
    merge_configs,
    read_pics_config,
)
from th_cli.validation import validate_directory_path, validate_file_path, validate_tc_params_file, validate_test_ids

# Constants
JSON_INDENT = 2

# Test cases that require the two-way talk browser verification server.
TWO_WAY_TALK_TEST_IDS: frozenset[str] = frozenset({"TC_WEBRTC_1_6"})


def _complete_test_ids(ctx: click.Context, param: click.Parameter, incomplete: str) -> list[CompletionItem]:
    """Complete a single test ID; lists of multiple tests are not completed."""
    if "," in incomplete:
        return []
    try:
        client = get_client(timeout=3)
        try:
            from th_cli.api_lib_autogen.api_client import SyncApis

            if tests := SyncApis(client).test_collections_api.read_test_collections_api_v1_test_collections__get():
                from th_cli.commands.available_tests import _extract_test_cases

                return [
                    CompletionItem(item["id"])
                    for item in _extract_test_cases(tests)
                    if item["id"].startswith(incomplete)
                ]
        finally:
            client.close()
    except Exception:
        return []
    return []


class _RunTestsCommand(click.Command):
    """Command that only treats arguments after a literal ``--`` as test parameters.

    Options before ``--`` are parsed strictly, so a typo such as ``--prompt_timeout``
    fails with "No such option" (plus a suggestion) instead of being forwarded to the
    test runner as an extra test parameter. Everything after ``--`` is kept untouched
    in ``ctx.args`` for ``_parse_extra_args``.
    """

    def parse_args(self, ctx: click.Context, args: list[str]) -> list[str]:
        if "--" in args:
            separator = args.index("--")
            cli_args, inline_args = args[:separator], args[separator + 1 :]
        else:
            cli_args, inline_args = args, []
        remaining = super().parse_args(ctx, cli_args)
        self._reject_misplaced_options(ctx, inline_args)
        ctx.args = inline_args
        return remaining

    def _reject_misplaced_options(self, ctx: click.Context, inline_args: list[str]) -> None:
        """Fail if an option of this command was put after ``--``.

        After ``--`` everything goes to the test runner, which would reject (or
        ignore) e.g. ``-- --prompt-timeout 5``. Dashes and underscores are treated
        alike, so the common ``--prompt_timeout`` typo is caught too.
        """
        own_options = {
            opt.lstrip("-").replace("_", "-")
            for param in self.params
            for opt in (*param.opts, *param.secondary_opts)
            if opt.startswith("--")
        }
        for arg in inline_args:
            if arg.startswith("--") and arg[2:].replace("_", "-") in own_options:
                raise click.UsageError(
                    f"'{arg}' is an option of run-tests, not a test parameter: " "pass it before the '--' separator.",
                    ctx,
                )


@click.command(
    cls=_RunTestsCommand,
    no_args_is_help=True,
    short_help=colorize_help("CLI execution of a test run"),
    help=colorize_cmd_help("run_tests", "CLI execution of a test run from selected tests"),
)
@click.option(
    "--tests-list",
    "-t",
    required=True,
    shell_complete=_complete_test_ids,
    help=colorize_help("List of test cases to execute. For example: TC-ACE-1.1,TC_ACE_1_3"),
)
@click.option(
    "--title",
    "-n",
    default=lambda: str(datetime.datetime.now().strftime("%Y-%m-%d-%H:%M:%S")),
    show_default="timestamp",
    help=colorize_help("Name of the test run execution"),
)
@click.option(
    "--config",
    "-c",
    type=click.Path(file_okay=True, dir_okay=False),
    help=colorize_help(
        "JSON config file location. If not provided, the project's default " "configuration will be used."
    ),
)
@click.option(
    "--pics-config-folder",
    "-p",
    type=click.Path(file_okay=False, dir_okay=True),
    help=colorize_help("Directory containing PICS XML configuration files. If not provided, no PICS will be used."),
)
@click.option(
    "--tc-params-file",
    "-m",
    type=click.Path(file_okay=True, dir_okay=False),
    help=colorize_help(
        "Path to a JSON file that maps TC IDs to their test_parameters "
        "(e.g. int-arg, string-arg, timeout). Entries are matched "
        "case-insensitively with separators - _ . normalised. "
        "TC IDs not found in the file are silently skipped."
        "\n\n\b\nNOTE — Configuration precedence (lowest → highest priority):\n"
        "  1. Project config        (persistent, from TH project)\n"
        "  2. --tc-params-file      ← this option\n"
        "  3. --config file         (execution-only override)\n"
        "  4. -- inline args        (e.g. -- --int-arg PIXIT.X:1)\n"
        "\nHigher-priority sources always win on conflicting keys."
    ),
)
@click.option(
    "--project-id",
    type=int,
    help=colorize_help(
        "Project ID that this test run belongs to. " "If not provided, uses the default 'CLI Project Execution' in TH."
    ),
)
@click.option(
    "--no-color",
    is_flag=True,
    help=colorize_help("Disable colored output for test execution status."),
)
@click.option(
    "--no-streaming",
    is_flag=True,
    help=colorize_help("Disable real-time log streaming via web browser (enabled by default)."),
)
@click.option(
    "--prompt-timeout",
    type=int,
    help=colorize_help(
        "Override the user-prompt response timeout in seconds for this run only " "(th_config.prompt_timeout_seconds)."
    ),
)
@click.option(
    "--time-summary/--no-time-summary",
    default=True,
    show_default=True,
    help=colorize_help(
        "Print the execution time summary (per test case, suite and overall) at the end of the run. "
        "--timing-json still writes the file when the summary is hidden."
    ),
)
@click.option(
    "--timing-json",
    type=click.Path(file_okay=True, dir_okay=False),
    help=colorize_help("Write the execution time summary (per test case, suite and overall) to this JSON file."),
)
@async_cmd
@click.pass_context
async def run_tests(
    ctx: click.Context,
    title: str,
    tests_list: str,
    config: str | None = None,
    pics_config_folder: str | None = None,
    tc_params_file: str | None = None,
    project_id: int | None = None,
    no_color: bool = False,
    no_streaming: bool = False,
    prompt_timeout: int | None = None,
    time_summary: bool = True,
    timing_json: str | None = None,
) -> None:
    """Execute a CLI test run from selected test cases.

    Args:
        ctx: Click context containing extra arguments
        title: Name/title for the test run execution
        tests_list: Comma-separated list of test case identifiers
        config: Optional path to JSON configuration file
        pics_config_folder: Optional path to directory containing PICS XML files
        tc_params_file: Optional path to TC parameters mapping JSON file
        project_id: Optional project ID for the test run
        time_summary: Whether to print the execution time summary at the end
        timing_json: Optional path to write the execution time summary as JSON
        no_color: Flag to disable colored output
        prompt_timeout: Optional override for the user-prompt response timeout (seconds)

    Raises:
        CLIError: If there are validation or execution errors (e.g. bad config, API/connection
            failures). This is distinct from individual test case failures, which are reported
            via the results summary and a non-zero process exit code instead.
    """
    # Extract and parse extra arguments from context (args after --)
    extra_test_params = _parse_extra_args(list(ctx.args)) if ctx.args else {}

    # Set color preference if specified
    if no_color:
        set_colors_enabled(False)

    # Validate inputs and convert each test separated by comma to a list
    validated_test_ids = validate_test_ids(tests_list)

    if config:
        config_path = validate_file_path(config, must_exist=True)
        config = str(config_path)

    if pics_config_folder:
        pics_path = validate_directory_path(pics_config_folder, must_exist=True)
        pics_config_folder = str(pics_path)

    if tc_params_file:
        tc_params_path = validate_tc_params_file(tc_params_file)
        tc_params_file = str(tc_params_path)

    client = None
    _webrtc_handler = None
    # Set when at least one test case ended in FAILED/ERROR, so run-tests can be used as a
    # CI gate. Checked and acted on after the try/except/finally below so that a test-case
    # failure is never mistaken for (or reported through) the CLIError/infrastructure-failure
    # path.
    exit_code = 0
    try:
        client = get_client()
        async_apis = AsyncApis(client)
        test_collections_api = async_apis.test_collections_api

        # Configure new log output for test with real-time streaming (enabled by default)
        enable_streaming = not no_streaming
        log_path = test_logging.configure_logger_for_run(title=title, enable_log_streaming=enable_streaming)

        # Retrieve CLI project
        cli_project = await _get_cli_project(async_apis, project_id)

        # Get project config and convert to dict
        project_config = await _get_project_config(async_apis, cli_project)
        project_config_dict = convert_nested_to_dict(project_config)

        # Create execution config. If a config file is provided, load it separately
        # so its test_parameters can be re-applied after the mapping file merge
        # (keeping the correct priority order: project < mapping file < --config).
        # Without a config file we just deep-copy the project config.
        config_data: dict[str, Any] | None = None
        if config:
            config_data = load_json_config(config)
            test_run_config = merge_configs(project_config_dict, config_data)
            click.echo(colorize_key_value("Config Used (Execution Only)", test_run_config))
        else:
            test_run_config = copy.deepcopy(project_config_dict)
            click.echo(colorize_key_value("Config Used (From Project)", project_config_dict))

        # Read PICS configuration if provided via CLI (execution-only, not persisted)
        # Otherwise use PICS from project (persistent)
        execution_pics: dict[str, Any] | None = None
        if pics_config_folder:
            execution_pics = read_pics_config(pics_config_folder)
            click.echo(colorize_key_value("PICS Used (Execution Only)", json.dumps(execution_pics, indent=JSON_INDENT)))
        else:
            execution_pics = await _get_project_pics(cli_project)
            click.echo(colorize_key_value("PICS Used (From Project)", json.dumps(execution_pics, indent=JSON_INDENT)))

        # Auto-populate test_parameters from a TC params mapping file.
        # Priority (low → high): project config < mapping file < --config < -- inline args
        #
        # At this point test_run_config already contains the result of
        # merge_configs(project, --config), so we can't tell which
        # test_parameters came from the project and which from --config.
        # To honour the correct priority we:
        #   1. Start from the project-only test_parameters (lowest priority).
        #   2. Layer the mapping file on top.
        #   3. Re-apply --config test_parameters on top of that.
        if tc_params_file:
            mapping_params, missing_ids = load_tc_params_mapping(tc_params_file, validated_test_ids)
            if missing_ids:
                click.echo(
                    colorize_warning(
                        f"TC params mapping: no entry found for "
                        f"{', '.join(missing_ids)} — "
                        "using existing config or defaults for those tests"
                    )
                )
            if mapping_params:
                click.echo(
                    colorize_key_value(
                        "TC Params from Mapping File (Execution Only)",
                        json.dumps(mapping_params, indent=JSON_INDENT),
                    )
                )
                if "test_parameters" not in test_run_config or test_run_config["test_parameters"] is None:
                    test_run_config["test_parameters"] = {}

                # Step 1+2: project params then mapping file (mapping wins over project).
                project_test_params = project_config_dict.get("test_parameters") or {}
                test_run_config["test_parameters"] = {
                    **project_test_params,
                    **mapping_params,
                }

                # Step 3: re-apply --config test_parameters so they win over the mapping.
                if config_data:
                    config_test_params = config_data.get("test_parameters") or {}
                    test_run_config["test_parameters"].update(config_test_params)

        # Merge extra test parameters if provided (temporary for this execution only)
        if extra_test_params:
            click.echo(
                colorize_key_value(
                    "Extra SDK Test Parameters (Execution Only)", json.dumps(extra_test_params, indent=JSON_INDENT)
                )
            )
            if "test_parameters" not in test_run_config or test_run_config["test_parameters"] is None:
                test_run_config["test_parameters"] = {}
            test_run_config["test_parameters"].update(extra_test_params)

        # Override the user-prompt timeout if provided (execution-only, not persisted)
        if prompt_timeout is not None:
            click.echo(colorize_key_value("Prompt Timeout Used (Execution Only)", f"{prompt_timeout}s"))
            test_run_config = merge_configs(test_run_config, {"th_config": {"prompt_timeout_seconds": prompt_timeout}})

        # Retrieve available test collections to build test selection
        test_collections = await test_collections_api.read_test_collections_api_v1_test_collections__get()
        selected_tests_dict, unmatched_test_ids = build_test_selection(test_collections, validated_test_ids)
        if unmatched_test_ids:
            raise CLIError(
                f"No matching test case found for: {', '.join(unmatched_test_ids)} — aborting before starting the run"
            )

        click.echo(colorize_key_value("Selected tests", json.dumps(selected_tests_dict, indent=JSON_INDENT)))

        # Display log streaming URL if available
        log_stream_url = test_logging.get_log_stream_url()
        if log_stream_url:
            border = click.style("═" * 60, fg="cyan", bold=True)
            click.echo("")
            click.echo(border)
            click.echo(click.style("  📋 Real-Time Log Viewer Available", fg="cyan", bold=True))
            click.echo(border)
            click.echo(click.style("  View logs in real-time at:", fg="bright_white", bold=True))
            click.echo("  " + click.style(f"{log_stream_url}", fg="cyan", bold=True, underline=True))
            click.echo(click.style("  Logs will stream automatically as tests execute", fg="bright_white"))
            click.echo(border)
            click.echo("")

        new_test_run = await _create_new_test_run_cli(
            async_apis,
            selected_tests=selected_tests_dict,
            title=title,
            execution_config=test_run_config,
            execution_pics=execution_pics,
            project_id=project_id,
        )
        test_logging.set_download_run_id(new_test_run.id)
        if _contains_webrtc_two_way_talk(selected_tests_dict):
            _webrtc_handler = TwoWayTalkHandler(port=8999)
            _webrtc_handler.start_waiting()
            await _print_webrtc_banner_and_wait(th_config.hostname, _webrtc_handler)
        else:
            _webrtc_handler = None
        socket = TestRunSocket(new_test_run, test_run_config, two_way_talk_handler=_webrtc_handler)
        socket_task = asyncio.create_task(socket.connect_websocket())
        new_test_run = await _start_test_run(async_apis, new_test_run)
        socket.run = new_test_run
        try:
            await socket_task
        finally:
            # Also covers aborted/failed runs: print timing for whatever executed.
            await _report_execution_time(async_apis, new_test_run.id, timing_json, time_summary)

        # Defense in depth: connect_websocket() already raises IncompleteTestRunError
        # if the connection dropped before the run reached a terminal state. This
        # covers the other way results can be incomplete - the terminal TestRunUpdate
        # arrived, but fewer test_case updates were tallied than were selected (e.g.
        # a case update was dropped in transit). Either way, don't trust a partial
        # tally as a genuine pass/fail summary.
        expected_count = socket.expected_test_case_count()
        actual_count = len(socket.test_case_final_states)
        if actual_count < expected_count:
            raise IncompleteTestRunError(
                f"Test run finished, but only {actual_count} of {expected_count} selected "
                "test case(s) have results; the run may have been interrupted."
            )

        results_summary = socket.format_results_summary()
        click.echo("")
        if socket.has_test_failures():
            click.echo(colorize_error(f"Results: {results_summary}"))
            exit_code = 1
        else:
            click.echo(colorize_success(f"Results: {results_summary}"))
        click.echo(colorize_key_value("Log output in", italic(log_path)))
    except CLIError:
        raise  # Re-raise CLI errors
    except Exception as e:
        raise unexpected_error("Unexpected error during test execution", e) from e
    finally:
        # Stop log streaming
        test_logging.stop_log_streaming()

        if client:
            await client.aclose()
        if _webrtc_handler:
            _webrtc_handler.stop()

    if exit_code:
        ctx.exit(exit_code)


async def _report_execution_time(
    async_apis: AsyncApis, run_id: int, timing_json: str | None = None, show_summary: bool = True
) -> None:
    """Print the elapsed-time summary for a finished run (best effort, never raises).

    Timestamps are read from the backend, which records them per run, suite and test case.
    A failure here must not mask the run's own result or error, so it only warns.
    """
    if not (show_summary or timing_json):
        return  # nothing to print or write, so skip the API call
    try:
        read_run = async_apis.test_run_executions_api.read_test_run_execution_api_v1_test_run_executions__id__get
        summary = build_execution_time_summary(await read_run(id=run_id))
        if show_summary:
            click.echo("")
            click.echo(format_execution_time_summary(summary))
        if timing_json:
            with open(timing_json, "w", encoding="utf-8") as f:
                json.dump(summary, f, indent=JSON_INDENT)
            click.echo(colorize_key_value("Execution time JSON in", italic(timing_json)))
    except Exception as e:  # noqa: BLE001 - reporting must not change the run outcome
        click.echo(colorize_error(f"Could not print execution time summary: {e}"), err=True)


async def _get_cli_project(async_apis: AsyncApis, project_id: int | None = None) -> m.Project:
    """Retrieve the project to use for the CLI test run execution.
    Args:
        async_apis: AsyncApis instance for making API calls
        project_id: Optional project ID to retrieve. If None, retrieves the default CLI project.
    Returns:
        Project object to use for the test run execution
    Raises:
        CLIError: If the specified project ID does not exist or if the default CLI project cannot be found
    """
    projects_api = async_apis.projects_api

    if project_id is not None:
        try:
            return await projects_api.read_project_api_v1_projects__id__get(id=project_id)
        except UnexpectedResponse as e:
            raise CLIError(f"Could not retrieve project with ID '{project_id}': {e}")

    # If no project ID provided, search for the default CLI project by name
    try:
        projects = await projects_api.read_projects_api_v1_projects__get(skip=0, limit=None)
        for project in projects:
            if project.name == DEFAULT_CLI_PROJECT_NAME:
                return project
    except UnexpectedResponse as e:
        click.echo(colorize_warning(f"Warning: Could not retrieve CLI default project: {e}"))

    return None


async def _get_project_config(async_apis: AsyncApis, cli_project: m.Project | None = None) -> dict[str, Any]:
    """Retrieve project configuration for given project ID or default configuration.

    Args:
        async_apis: AsyncApis instance for making API calls
        cli_project: Optional CLI project object to retrieve the project configuration

    Returns:
        Dictionary containing project configuration

    Raises:
        May raise API-related exceptions if default config retrieval fails
    """
    try:
        if cli_project is not None and cli_project.config is not None:
            return cli_project.config
    except UnexpectedResponse as e:
        msg = (
            f"Could not retrieve configuration for project ID '{cli_project.id}': {e}"
            "Falling back to default configuration."
        )
        click.echo(colorize_warning(f"Warning: {msg}"))

    projects_api = async_apis.projects_api
    return await projects_api.default_config_api_v1_projects_default_config_get()


async def _get_project_pics(cli_project: m.Project | None = None) -> dict[str, Any]:
    """Retrieve project PICS for given project ID.

    Args:
        async_apis: AsyncApis instance for making API calls
        cli_project: Optional CLI project object to retrieve PICS from

    Returns:
        Dictionary containing project PICS, or empty PICS dict if no project or PICS found

    Raises:
        May raise API-related exceptions if project retrieval fails
    """
    try:
        # Convert PICS model to dict if it exists, otherwise return empty PICS
        if cli_project is not None and cli_project.pics is not None:
            return convert_nested_to_dict(cli_project.pics)
    except UnexpectedResponse as e:
        click.echo(colorize_warning(f"Warning: Could not retrieve PICS for project ID '{cli_project.id}': {e}"))
    return {"clusters": {}}


def _contains_webrtc_two_way_talk(selected_tests: dict[str, Any]) -> bool:
    """Return True if any two-way talk test is among the selected tests."""
    return any(_dict_contains_key(selected_tests, tc) for tc in TWO_WAY_TALK_TEST_IDS)


def _dict_contains_key(d: Any, target: str) -> bool:
    """Recursively search a nested dict for a specific key."""
    if isinstance(d, dict):
        if target in d:
            return True
        return any(_dict_contains_key(v, target) for v in d.values())
    return False


async def _print_webrtc_banner_and_wait(hostname: str, handler: Any) -> None:
    """Print a prominent banner for two-way talk tests and wait until the browser opens the page."""
    # Resolve to actual LAN IP if hostname resolves to any loopback address
    try:
        resolved = _socket.gethostbyname(hostname)
    except _socket.gaierror:
        resolved = hostname
    if resolved.startswith("127.") or resolved == "::1":
        hostname = _twt_mod._get_local_ip()

    url = f"http://{hostname}:8999"
    border = click.style("═" * 57, fg="yellow", bold=True)
    click.echo(border)
    click.echo(click.style("  ⚠  WebRTC Two-Way Talk — Action Required  ⚠", fg="yellow", bold=True))
    click.echo(border)
    click.echo(click.style("  Open this URL in a browser NOW and keep it open:", fg="bright_white", bold=True))
    click.echo("  " + click.style(f"{url}", fg="cyan", bold=True, underline=True))
    click.echo(click.style("  The page will connect to the DUT automatically.", fg="bright_white"))
    click.echo(click.style("  You will be asked to select PASS or FAIL during the test.", fg="bright_white"))
    click.echo(border)
    click.echo("")

    click.echo(click.style("  Waiting for browser to open the page...", fg="yellow"))
    connected = await asyncio.get_event_loop().run_in_executor(None, handler.wait_for_browser, 120.0)
    if connected:
        click.echo(click.style("  ✔ Browser connected — starting test.", fg="green", bold=True))
    else:
        click.echo(click.style("  ⚠ Browser not detected — proceeding anyway.", fg="yellow", bold=True))
    click.echo("")


def _parse_extra_args(args: list[str]) -> dict[str, str]:
    """Parse extra arguments from -- separator into test_parameters format.

    Converts arguments as ['--int-arg', 'some-arg:2', '--bool-arg', 'flag:true']
    into {'int-arg': 'some-arg:2', 'bool-arg': 'flag:true'}

    Args:
        args: List of arguments after the -- separator

    Returns:
        Dictionary of parameter name to value mappings
    """
    params: dict[str, str] = {}
    i = 0

    while i < len(args):
        arg = args[i]

        # Skip non-flag arguments or subsequent --
        if not arg.startswith("-") or arg == "--":
            i += 1
            continue

        # Extract parameter name (remove leading dashes)
        if arg.startswith("--"):
            param_name = arg[2:]
        else:
            param_name = arg[1:]

        # Check if next argument exists and is a value (not a flag)
        has_value = i + 1 < len(args) and not args[i + 1].startswith("-")

        if has_value:
            params[param_name] = args[i + 1]
            i += 2  # Skip both parameter and value
        else:
            # Flag without value (e.g., --verbose)
            params[param_name] = ""
            i += 1

    return params


async def _create_new_test_run_cli(
    async_apis: AsyncApis,
    selected_tests: dict[str, Any],
    title: str,
    execution_config: dict[str, Any] | None = None,
    execution_pics: dict[str, Any] | None = None,
    project_id: int | None = None,
) -> m.TestRunExecutionWithChildren:
    """Create a new test run execution via the CLI.

    Args:
        async_apis: AsyncApis instance for making API calls
        selected_tests: Dictionary of selected test cases
        title: Title for the test run
        execution_config: Optional execution-specific configuration (temporary)
        execution_pics: Optional execution-specific PICS (temporary)
        project_id: Optional project ID

    Returns:
        Created TestRunExecutionWithChildren object

    Raises:
        CLIError: If test run creation fails
    """
    click.echo(colorize_key_value("Creating new test run with title", title))

    test_run_in = m.TestRunExecutionCreate(title=title, project_id=project_id)
    json_body = m.BodyCreateCliTestRunExecutionApiV1TestRunExecutionsCliPost(
        test_run_execution_in=test_run_in,
        selected_tests=selected_tests,
        execution_config=execution_config,
        execution_pics=execution_pics,
        certification_mode=False,
    )

    try:
        test_run_executions_api = async_apis.test_run_executions_api
        return await test_run_executions_api.create_cli_test_run_execution_api_v1_test_run_executions_cli_post(
            json_body
        )
    except UnexpectedResponse as e:
        handle_api_error(e, "create test run execution")


async def _start_test_run(
    async_apis: AsyncApis, test_run: m.TestRunExecutionWithChildren
) -> m.TestRunExecutionWithChildren:
    """Start a test run execution.

    Args:
        async_apis: AsyncApis instance for making API calls
        test_run: TestRunExecutionWithChildren object to start

    Returns:
        Updated TestRunExecutionWithChildren object after starting

    Raises:
        CLIError: If test run start fails
    """
    test_run_executions_api = async_apis.test_run_executions_api
    header = colorize_header("Starting Test run")
    title = colorize_key_value("Title", test_run.title)
    test_run_id = colorize_key_value("ID", str(test_run.id))

    click.echo("")
    click.echo(f"{header}:\n- {title}\n- {test_run_id}\n")

    try:
        return await test_run_executions_api.start_test_run_execution_api_v1_test_run_executions__id__start_post(
            id=test_run.id
        )
    except UnexpectedResponse as e:
        handle_api_error(e, "start test run")
