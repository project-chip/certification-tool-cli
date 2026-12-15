#
# Copyright (c) 2026 Project CHIP Authors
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

import click

from th_cli.api_lib_autogen.api_client import SyncApis
from th_cli.api_lib_autogen.exceptions import UnexpectedResponse, describe_error
from th_cli.client import get_client
from th_cli.colorize import colorize_cmd_help, colorize_help, colorize_warning
from th_cli.exceptions import CLIError, backend_hint_for, handle_api_error

UNAVAILABLE_MESSAGE = (
    "The options of the SDK test runner are not available, so the backend does not validate the test "
    "parameters of Python tests. They are read when the backend starts and on 'th-cli rescan-tests'."
)
HELP_UNAVAILABLE_MESSAGE = (
    "The help text of the SDK test runner is not available. It is read when the backend starts "
    "and on 'th-cli rescan-tests'."
)


@click.command(
    short_help=colorize_help("List the options accepted by the SDK Python test runner"),
    help=colorize_cmd_help(
        "runner_options",
        "List the options of the SDK Python test runner, which can be passed after '--' in run-tests "
        "or used as test parameters",
    ),
)
@click.option(
    "--json",
    "as_json",
    is_flag=True,
    default=False,
    help=colorize_help("Print the raw JSON response"),
)
@click.option(
    "--details",
    is_flag=True,
    default=False,
    help=colorize_help("Print the full help text of the runner, with the description of each option"),
)
def runner_options(as_json: bool = False, details: bool = False) -> None:
    """List the options accepted by the SDK Python test runner"""
    client = None
    try:
        client = get_client()
        sync_apis: SyncApis = SyncApis(client)
        response = sync_apis.test_collections_api.read_runner_options_api_v1_test_collections_runner_options_get()

        if response is None:
            raise CLIError("Server did not return the runner options")

        if as_json:
            click.echo(response.model_dump_json(indent=2))
            return

        if not response.available:
            # stderr, so that the output can still be piped
            click.echo(colorize_warning(UNAVAILABLE_MESSAGE), err=True)
            return

        if details:
            if response.help:
                click.echo(response.help.rstrip())
            else:
                click.echo(colorize_warning(HELP_UNAVAILABLE_MESSAGE), err=True)
            return

        for option in response.options or []:
            click.echo(f"--{option}")
    except CLIError:
        raise  # Re-raise CLI Errors as-is
    except UnexpectedResponse as e:
        handle_api_error(e, "read the runner options")
    except Exception as e:
        raise CLIError(
            f"Could not read the runner options: {describe_error(e)}. "
            "Please check if the API server is running and accessible."
            f"{backend_hint_for(e)}"
        )
    finally:
        if client:
            client.close()
