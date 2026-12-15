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

"""Tests for the runner_options command."""

import json
from unittest.mock import Mock, patch

import pytest
from click.testing import CliRunner
from httpx import ConnectError

from th_cli.api_lib_autogen import models as api_models
from th_cli.api_lib_autogen.exceptions import ResponseHandlingException, UnexpectedResponse
from th_cli.commands.runner_options import UNAVAILABLE_MESSAGE, runner_options
from th_cli.exceptions import BACKEND_HINT


def _invoke(cli_runner: CliRunner, mock_sync_apis: Mock, mock_api_client: Mock, *args: str):
    with patch("th_cli.commands.runner_options.get_client", return_value=mock_api_client):
        with patch("th_cli.commands.runner_options.SyncApis", return_value=mock_sync_apis):
            return cli_runner.invoke(runner_options, list(args))


def _api(mock_sync_apis: Mock) -> Mock:
    return mock_sync_apis.test_collections_api.read_runner_options_api_v1_test_collections_runner_options_get


@pytest.mark.unit
@pytest.mark.cli
class TestRunnerOptionsCommand:
    def test_lists_options_with_dashes(
        self, cli_runner: CliRunner, mock_sync_apis: Mock, mock_api_client: Mock
    ) -> None:
        _api(mock_sync_apis).return_value = api_models.RunnerOptions(available=True, options=["int-arg", "timeout"])

        result = _invoke(cli_runner, mock_sync_apis, mock_api_client)

        assert result.exit_code == 0
        assert result.output.splitlines() == ["--int-arg", "--timeout"]
        mock_api_client.close.assert_called_once()

    def test_json_prints_the_raw_response(
        self, cli_runner: CliRunner, mock_sync_apis: Mock, mock_api_client: Mock
    ) -> None:
        _api(mock_sync_apis).return_value = api_models.RunnerOptions(available=True, options=["int-arg", "timeout"])

        result = _invoke(cli_runner, mock_sync_apis, mock_api_client, "--json")

        assert result.exit_code == 0
        assert json.loads(result.output) == {"available": True, "options": ["int-arg", "timeout"], "help": None}

    def test_unavailable_warns_and_lists_nothing(
        self, cli_runner: CliRunner, mock_sync_apis: Mock, mock_api_client: Mock
    ) -> None:
        _api(mock_sync_apis).return_value = api_models.RunnerOptions(available=False, options=[])

        result = _invoke(cli_runner, mock_sync_apis, mock_api_client)

        assert result.exit_code == 0
        assert UNAVAILABLE_MESSAGE in " ".join(result.output.split())
        assert "--" not in result.output.replace(UNAVAILABLE_MESSAGE, "")

    def test_unavailable_json(self, cli_runner: CliRunner, mock_sync_apis: Mock, mock_api_client: Mock) -> None:
        _api(mock_sync_apis).return_value = api_models.RunnerOptions(available=False, options=[])

        result = _invoke(cli_runner, mock_sync_apis, mock_api_client, "--json")

        assert result.exit_code == 0
        assert json.loads(result.output) == {"available": False, "options": [], "help": None}

    def test_api_error(self, cli_runner: CliRunner, mock_sync_apis: Mock, mock_api_client: Mock) -> None:
        _api(mock_sync_apis).side_effect = UnexpectedResponse(status_code=500, content=b"boom")

        result = _invoke(cli_runner, mock_sync_apis, mock_api_client)

        assert result.exit_code == 1
        assert "Failed to read the runner options (Status: 500)" in result.output
        mock_api_client.close.assert_called_once()

    def test_connection_error(self, cli_runner: CliRunner, mock_sync_apis: Mock, mock_api_client: Mock) -> None:
        _api(mock_sync_apis).side_effect = ResponseHandlingException(ConnectError("connection refused"))

        result = _invoke(cli_runner, mock_sync_apis, mock_api_client)

        assert result.exit_code == 1
        assert "Could not read the runner options" in result.output
        assert BACKEND_HINT in result.output

    def test_details_prints_the_help_text(
        self, cli_runner: CliRunner, mock_sync_apis: Mock, mock_api_client: Mock
    ) -> None:
        _api(mock_sync_apis).return_value = api_models.RunnerOptions(
            available=True, options=["timeout"], help="usage: runner\n  --timeout TIMEOUT  seconds to wait\n"
        )

        result = _invoke(cli_runner, mock_sync_apis, mock_api_client, "--details")

        assert result.exit_code == 0
        assert result.output == "usage: runner\n  --timeout TIMEOUT  seconds to wait\n"

    def test_details_without_help_text_warns(
        self, cli_runner: CliRunner, mock_sync_apis: Mock, mock_api_client: Mock
    ) -> None:
        _api(mock_sync_apis).return_value = api_models.RunnerOptions(available=True, options=["timeout"], help=None)

        result = _invoke(cli_runner, mock_sync_apis, mock_api_client, "--details")

        assert result.exit_code == 0
        assert "help text of the SDK test runner is not available" in " ".join(result.output.split())
