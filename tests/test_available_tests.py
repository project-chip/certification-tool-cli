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
"""Tests for the available_tests command."""

import json
import re
from typing import Any
from unittest.mock import Mock, patch

import click
import pytest
from click.testing import CliRunner

from th_cli.api_lib_autogen import models as api_models
from th_cli.api_lib_autogen.exceptions import UnexpectedResponse
from th_cli.colorize import set_colors_enabled
from th_cli.commands.available_tests import (
    _extract_cluster_from_test_id,
    _extract_test_cases,
    _generate_compact,
    _generate_grouped_by_cluster,
    available_tests,
)
from th_cli.exceptions import ConfigurationError


@pytest.mark.unit
@pytest.mark.cli
class TestAvailableTestsCommand:
    """Test cases for the available_tests command."""

    def test_available_tests_success_yaml_output(
        self,
        cli_runner: CliRunner,
        mock_sync_apis: Mock,
        mock_api_client: Mock,
        sample_test_collections: api_models.TestCollections,
    ) -> None:
        """Test successful available tests retrieval with YAML output (default)."""
        # Arrange
        api = mock_sync_apis.test_collections_api.read_test_collections_api_v1_test_collections__get

        api.return_value = sample_test_collections
        with patch("th_cli.commands.available_tests.get_client", return_value=mock_api_client):
            with patch("th_cli.commands.available_tests.SyncApis", return_value=mock_sync_apis):
                # Act
                result = cli_runner.invoke(available_tests)

        # Assert
        assert result.exit_code == 0
        # Should contain YAML formatted output (not JSON)
        assert "SDK YAML Tests:" in result.output
        assert "FirstChipToolSuite:" in result.output
        assert "TC-ACE-1.1:" in result.output
        api.assert_called_once()
        mock_api_client.close.assert_called_once()

    def test_available_tests_success_json_output(
        self,
        cli_runner: CliRunner,
        mock_sync_apis: Mock,
        sample_test_collections: api_models.TestCollections,
    ) -> None:
        """Test successful available tests retrieval with JSON output."""
        # Arrange
        api = mock_sync_apis.test_collections_api.read_test_collections_api_v1_test_collections__get

        api.return_value = sample_test_collections
        with patch("th_cli.commands.available_tests.SyncApis", return_value=mock_sync_apis):
            # Act
            result = cli_runner.invoke(available_tests, ["--json"])

        # Assert
        assert result.exit_code == 0
        # Should contain JSON formatted output
        assert '"test_collections"' in result.output
        assert '"SDK YAML Tests"' in result.output
        assert '"FirstChipToolSuite"' in result.output
        api.assert_called_once()

    def test_available_tests_empty_collections(
        self,
        cli_runner: CliRunner,
        mock_sync_apis: Mock,
        mock_api_client: Mock,
    ) -> None:
        """Test handling of empty test collections."""
        # Arrange
        mock_sync_apis.test_collections_api.read_test_collections_api_v1_test_collections__get.return_value = None

        with patch("th_cli.commands.available_tests.get_client", return_value=mock_api_client):
            with patch("th_cli.commands.available_tests.SyncApis", return_value=mock_sync_apis):
                # Act
                result = cli_runner.invoke(available_tests)

        # Assert
        assert result.exit_code == 1
        assert "Error: Server did not return test_collection" in result.output
        mock_api_client.close.assert_called_once()

    def test_available_tests_configuration_error(self, cli_runner: CliRunner) -> None:
        """Test available tests with configuration error."""
        # Arrange
        with patch(
            "th_cli.commands.available_tests.get_client", side_effect=ConfigurationError("Could not connect to server")
        ):
            # Act
            result = cli_runner.invoke(available_tests)

        # Assert
        assert result.exit_code == 1
        assert "Error: Could not connect to server" in result.output

    def test_available_tests_api_error(
        self,
        cli_runner: CliRunner,
        mock_sync_apis: Mock,
        mock_api_client: Mock,
    ) -> None:
        """Test available tests with API error."""
        # Arrange
        api_exception = UnexpectedResponse(
            status_code=500,
            content=b"Internal Server Error",
        )
        api = mock_sync_apis.test_collections_api.read_test_collections_api_v1_test_collections__get

        api.side_effect = api_exception
        with patch("th_cli.commands.available_tests.get_client", return_value=mock_api_client):
            with patch("th_cli.commands.available_tests.SyncApis", return_value=mock_sync_apis):
                # Act
                result = cli_runner.invoke(available_tests)

        # Assert
        assert result.exit_code == 1
        assert "Error: Failed to get available tests (Status: 500) - Internal Server Error" in result.output
        mock_api_client.close.assert_called_once()

    def test_available_tests_generic_exception(
        self,
        cli_runner: CliRunner,
        mock_sync_apis: Mock,
        mock_api_client: Mock,
    ) -> None:
        """Test available tests with generic exception."""
        # Arrange
        api = mock_sync_apis.test_collections_api.read_test_collections_api_v1_test_collections__get

        api.side_effect = Exception("Network error")
        with patch("th_cli.commands.available_tests.get_client", return_value=mock_api_client):
            with patch("th_cli.commands.available_tests.SyncApis", return_value=mock_sync_apis):
                # Act
                result = cli_runner.invoke(available_tests)

        # Assert
        assert result.exit_code == 1
        assert "Could not fetch the available tests: Network error" in result.output
        assert "Please check if the API server is running and accessible" in result.output
        mock_api_client.close.assert_called_once()

    def test_available_tests_transport_error_suggests_doctor(
        self, cli_runner: CliRunner, mock_sync_apis: Mock, mock_api_client: Mock
    ) -> None:
        """An empty-text transport error names its type and points at `th-cli doctor`."""
        from httpx import ConnectError

        from th_cli.api_lib_autogen.exceptions import ResponseHandlingException
        from th_cli.exceptions import BACKEND_HINT

        api = mock_sync_apis.test_collections_api.read_test_collections_api_v1_test_collections__get
        api.side_effect = ResponseHandlingException(ConnectError(""))
        with patch("th_cli.commands.available_tests.get_client", return_value=mock_api_client):
            with patch("th_cli.commands.available_tests.SyncApis", return_value=mock_sync_apis):
                result = cli_runner.invoke(available_tests)

        assert result.exit_code == 1
        assert "ConnectError" in result.output
        assert BACKEND_HINT in result.output

    def test_available_tests_client_cleanup_on_exception(self, cli_runner: CliRunner, mock_api_client: Mock) -> None:
        """Test that client is properly cleaned up even when an exception occurs."""
        # Arrange
        with patch("th_cli.commands.available_tests.get_client", return_value=mock_api_client):
            with patch("th_cli.commands.available_tests.SyncApis", side_effect=Exception("API creation failed")):
                # Act
                result = cli_runner.invoke(available_tests)

        # Assert
        assert result.exit_code == 1
        mock_api_client.close.assert_called_once()

    def test_available_tests_help_message(self, cli_runner: CliRunner) -> None:
        """Test the help message for available_tests command."""
        # Act
        result = cli_runner.invoke(available_tests, ["--help"])

        # Assert
        assert result.exit_code == 0
        print(result.output)
        assert "available_tests" in result.output
        assert "Get a list of the available test" in result.output
        assert "--json" in result.output
        assert "Print JSON response for more details" in result.output

    @pytest.mark.parametrize("json_flag", [True, False])
    def test_available_tests_output_formats(
        self,
        cli_runner: CliRunner,
        mock_sync_apis: Mock,
        sample_test_collections: api_models.TestCollections,
        json_flag: bool,
    ) -> None:
        """Test available tests with both JSON and YAML output formats."""
        # Arrange
        api = mock_sync_apis.test_collections_api.read_test_collections_api_v1_test_collections__get

        api.return_value = sample_test_collections
        with patch("th_cli.commands.available_tests.SyncApis", return_value=mock_sync_apis):
            # Act
            args = ["--json"] if json_flag else []
            result = cli_runner.invoke(available_tests, args)

        # Assert
        assert result.exit_code == 0
        if json_flag:
            # JSON output should have quotes around keys
            assert '"test_collections"' in result.output
            assert '"SDK YAML Tests"' in result.output
        else:
            # YAML output should not have quotes around keys
            assert "test_collections:" in result.output
            assert "SDK YAML Tests:" in result.output

    def test_available_tests_complex_test_structure(
        self,
        cli_runner: CliRunner,
        mock_sync_apis: Mock,
    ) -> None:
        """Test available tests with complex test collection structure."""
        # Arrange
        complex_collections = api_models.TestCollections(
            test_collections={
                "Collection1": api_models.TestCollection(
                    name="Collection1",
                    path="/path/to/collection1",
                    test_suites={
                        "Suite1": api_models.TestSuite(
                            metadata=api_models.TestMetadata(
                                public_id="Suite1", version="2.0", title="Test Suite 1", description="First test suite"
                            ),
                            test_cases={
                                "TC-TEST-1.1": api_models.TestCase(
                                    metadata=api_models.TestMetadata(
                                        public_id="TC-TEST-1.1",
                                        version="2.0",
                                        title="Test Case 1.1",
                                        description="First test case",
                                    )
                                ),
                                "TC-TEST-1.2": api_models.TestCase(
                                    metadata=api_models.TestMetadata(
                                        public_id="TC-TEST-1.2",
                                        version="2.0",
                                        title="Test Case 1.2",
                                        description="Second test case",
                                    )
                                ),
                            },
                        ),
                        "Suite2": api_models.TestSuite(
                            metadata=api_models.TestMetadata(
                                public_id="Suite2", version="1.5", title="Test Suite 2", description="Second test suite"
                            ),
                            test_cases={},
                        ),
                    },
                )
            }
        )
        api = mock_sync_apis.test_collections_api.read_test_collections_api_v1_test_collections__get

        api.return_value = complex_collections
        with patch("th_cli.commands.available_tests.SyncApis", return_value=mock_sync_apis):
            # Act
            result = cli_runner.invoke(available_tests)

        # Assert
        assert result.exit_code == 0
        assert "Collection1:" in result.output
        assert "Suite1:" in result.output
        assert "Suite2:" in result.output
        assert "TC-TEST-1.1:" in result.output
        assert "TC-TEST-1.2:" in result.output

    @pytest.mark.parametrize(
        "status_code,content",
        [
            (400, "Bad Request"),
            (401, "Unauthorized"),
            (403, "Forbidden"),
            (404, "Not Found"),
            (500, "Internal Server Error"),
            (503, "Service Unavailable"),
        ],
    )
    def test_available_tests_various_api_errors(
        self, cli_runner: CliRunner, mock_sync_apis: Mock, status_code: int, content: str
    ) -> None:
        """Test available tests with various API error status codes."""
        # Arrange
        api_exception = UnexpectedResponse(
            status_code=status_code,
            content=content.encode("utf-8"),
        )
        api = mock_sync_apis.test_collections_api.read_test_collections_api_v1_test_collections__get

        api.side_effect = api_exception
        with patch("th_cli.commands.available_tests.SyncApis", return_value=mock_sync_apis):
            # Act
            result = cli_runner.invoke(available_tests)

        # Assert
        assert result.exit_code == 1
        assert f"Failed to get available tests (Status: {status_code})" in result.output
        assert content in result.output

    def test_available_tests_yaml_dump_functionality(
        self, cli_runner: CliRunner, mock_sync_apis: Mock, sample_test_collections: api_models.TestCollections
    ) -> None:
        """Test that YAML output is properly formatted and readable."""
        # Arrange
        api = mock_sync_apis.test_collections_api.read_test_collections_api_v1_test_collections__get

        api.return_value = sample_test_collections
        with patch("th_cli.commands.available_tests.SyncApis", return_value=mock_sync_apis):
            # Act
            result = cli_runner.invoke(available_tests)

        # Assert
        assert result.exit_code == 0
        # Check for YAML structure indicators
        assert "test_collections:" in result.output
        assert "  SDK YAML Tests:" in result.output or "SDK YAML Tests:" in result.output
        # Should not contain JSON-specific formatting
        assert '"test_collections":' not in result.output

    def test_available_tests_compact(
        self, cli_runner: CliRunner, mock_sync_apis: Mock, sample_test_collections: api_models.TestCollections
    ) -> None:
        """Test --compact flag shows test IDs with titles."""
        # Arrange
        api = mock_sync_apis.test_collections_api.read_test_collections_api_v1_test_collections__get
        api.return_value = sample_test_collections

        with patch("th_cli.commands.available_tests.SyncApis", return_value=mock_sync_apis):
            # Act
            result = cli_runner.invoke(available_tests, ["--compact"])

        # Assert
        assert result.exit_code == 0
        # Should contain test IDs with compact format (IDs only)
        assert "TC-ACE-1.1" in result.output
        assert "TC-ACE-1.2" in result.output
        assert "TC-CC-1.1" in result.output
        # Should not contain full YAML/JSON structure
        assert "test_collections:" not in result.output

    def test_available_tests_group_by_cluster(
        self, cli_runner: CliRunner, mock_sync_apis: Mock, sample_test_collections: api_models.TestCollections
    ) -> None:
        """Test --group-by-cluster flag groups tests by cluster."""
        # Arrange
        api = mock_sync_apis.test_collections_api.read_test_collections_api_v1_test_collections__get
        api.return_value = sample_test_collections

        with patch("th_cli.commands.available_tests.SyncApis", return_value=mock_sync_apis):
            # Act
            result = cli_runner.invoke(available_tests, ["--group-by-cluster"])

        # Assert
        assert result.exit_code == 0
        # Should contain cluster headers
        assert "ACE:" in result.output
        assert "CC:" in result.output
        # Should contain separator lines
        assert "----" in result.output or "---" in result.output
        # Should contain indented test cases under clusters
        assert "  TC-ACE-1.1" in result.output
        assert "  TC-CC-1.1" in result.output

    def test_available_tests_cluster_filter(
        self, cli_runner: CliRunner, mock_sync_apis: Mock, sample_test_collections: api_models.TestCollections
    ) -> None:
        """Test --cluster filter shows only tests from specified cluster."""
        # Arrange
        api = mock_sync_apis.test_collections_api.read_test_collections_api_v1_test_collections__get
        api.return_value = sample_test_collections

        with patch("th_cli.commands.available_tests.SyncApis", return_value=mock_sync_apis):
            # Act
            result = cli_runner.invoke(available_tests, ["--cluster", "ACE"])

        # Assert
        assert result.exit_code == 0
        # Should contain only ACE tests in detailed format
        assert "Test Cases for Cluster: ACE" in result.output
        assert "ID: TC-ACE-1.1" in result.output
        assert "ID: TC-ACE-1.2" in result.output
        # Should not contain CC tests
        assert "TC-CC-1.1" not in result.output

    def test_available_tests_cluster_filter_case_insensitive(
        self, cli_runner: CliRunner, mock_sync_apis: Mock, sample_test_collections: api_models.TestCollections
    ) -> None:
        """Test --cluster filter is case insensitive."""
        # Arrange
        api = mock_sync_apis.test_collections_api.read_test_collections_api_v1_test_collections__get
        api.return_value = sample_test_collections

        with patch("th_cli.commands.available_tests.SyncApis", return_value=mock_sync_apis):
            # Act
            result = cli_runner.invoke(available_tests, ["--cluster", "ace"])

        # Assert
        assert result.exit_code == 0
        # Should contain ACE tests in detailed format even with lowercase input
        assert "Test Cases for Cluster: ACE" in result.output
        assert "ID: TC-ACE-1.1" in result.output
        assert "ID: TC-ACE-1.2" in result.output

    def test_available_tests_cluster_and_compact_combined(
        self, cli_runner: CliRunner, mock_sync_apis: Mock, sample_test_collections: api_models.TestCollections
    ) -> None:
        """Test combining --cluster and --compact flags."""
        # Arrange
        api = mock_sync_apis.test_collections_api.read_test_collections_api_v1_test_collections__get
        api.return_value = sample_test_collections

        with patch("th_cli.commands.available_tests.SyncApis", return_value=mock_sync_apis):
            # Act
            result = cli_runner.invoke(available_tests, ["--cluster", "CC", "--compact"])

        # Assert
        assert result.exit_code == 0
        # Should contain only CC tests in compact format (IDs only)
        assert "TC-CC-1.1" in result.output
        # Should not contain ACE tests
        assert "TC-ACE-1.1" not in result.output

    def test_extract_cluster_from_test_id(self) -> None:
        # Test various patterns
        assert _extract_cluster_from_test_id("TC-ACE-1.1") == "ACE"
        assert _extract_cluster_from_test_id("TC-CADMIN-1.2") == "CADMIN"
        assert _extract_cluster_from_test_id("Test_TC_CC_1_1") == "CC"
        assert _extract_cluster_from_test_id("TC_WEBRTC_1_6") == "WEBRTC"
        assert _extract_cluster_from_test_id("TC_WEBRTCP_1_8") == "WEBRTCP"
        assert _extract_cluster_from_test_id("TC_WEBRTC-1.2") == "WEBRTC"
        assert _extract_cluster_from_test_id("TC_WEBRTCP-4.2") == "WEBRTCP"
        assert _extract_cluster_from_test_id("TC_AUDIO_1_6") == "AUDIO"

        # Test edge cases from real data
        assert _extract_cluster_from_test_id("TC_ACE_1_3-custom") == "ACE"
        assert _extract_cluster_from_test_id("TC_ACE_1_3_R-custom") == "ACE"
        assert _extract_cluster_from_test_id("TC_MCORE_FS_1_1") == "MCOREFS"
        assert _extract_cluster_from_test_id("TC_WebRTCP_2_1") == "WEBRTCP"
        assert _extract_cluster_from_test_id("TC_WebRTCR_2_1") == "WEBRTCR"
        assert _extract_cluster_from_test_id("TC-APPLAUNCHER-3.5") == "APPLAUNCHER"
        assert _extract_cluster_from_test_id("TC-CONTENTLAUNCHER-10.1") == "CONTENTLAUNCHER"

        assert _extract_cluster_from_test_id("SomeOtherTest") == "UNKNOWN"

    def test_generate_compact(
        self, cli_runner: CliRunner, mock_sync_apis: Mock, sample_test_collections: api_models.TestCollections
    ) -> None:
        """Test _generate_compact function with 4 elements per line."""
        # Arrange
        api = mock_sync_apis.test_collections_api.read_test_collections_api_v1_test_collections__get
        api.return_value = sample_test_collections

        with patch("th_cli.commands.available_tests.SyncApis", return_value=mock_sync_apis):
            # Extract test cases
            test_cases = _extract_test_cases(sample_test_collections)

            # Act
            result_lines = _generate_compact(test_cases)

        # Assert
        # Should have fewer lines since we put 4 elements per line
        assert len(result_lines) <= len(test_cases)
        # Each line should contain test case IDs
        for line in result_lines:
            # Lines should contain test case IDs
            assert "TC-" in line or "TC_" in line  # Support different formats
        # First line should contain first test case ID only
        assert any("TC-ACE-1.1" in line for line in result_lines)

    def test_generate_grouped_by_cluster(
        self, cli_runner: CliRunner, mock_sync_apis: Mock, sample_test_collections: api_models.TestCollections
    ) -> None:
        """Test _generate_grouped_by_cluster function with 4 elements per line."""
        # Arrange
        api = mock_sync_apis.test_collections_api.read_test_collections_api_v1_test_collections__get
        api.return_value = sample_test_collections

        with patch("th_cli.commands.available_tests.SyncApis", return_value=mock_sync_apis):
            # Extract test cases
            test_cases = _extract_test_cases(sample_test_collections)

            # Act
            result_lines = _generate_grouped_by_cluster(test_cases)

        # Assert
        result_text = "\n".join(result_lines)
        assert "ACE:" in result_text
        assert "CC:" in result_text
        # Check that tests within clusters use uniform spacing format
        ace_line_found = False
        for line in result_lines:
            # Look for lines with multiple ACE tests using double space separator
            if "TC-ACE" in line and "  " in line:
                ace_line_found = True
                break
        # Should find at least one line with multiple ACE tests
        assert ace_line_found or len([tc for tc in test_cases if tc["cluster"] == "ACE"]) < 4

    def test_available_tests_compact_four_per_line(
        self, cli_runner: CliRunner, mock_sync_apis: Mock, sample_test_collections: api_models.TestCollections
    ) -> None:
        """Test --compact flag shows 4 elements per line."""
        # Arrange
        api = mock_sync_apis.test_collections_api.read_test_collections_api_v1_test_collections__get
        api.return_value = sample_test_collections

        with patch("th_cli.commands.available_tests.SyncApis", return_value=mock_sync_apis):
            with patch("click.echo_via_pager") as mock_pager:
                # Act
                result = cli_runner.invoke(available_tests, ["--compact"])

        # Assert
        assert result.exit_code == 0
        # Should have called echo_via_pager
        mock_pager.assert_called_once()
        # Check that content contains spacing for multiple elements
        call_content = mock_pager.call_args[0][0]  # First argument (content)
        # Should contain test cases with uniform spacing (using double spaces)
        lines = call_content.split("\n")
        uniform_spacing_found = any("  " in line and "TC-" in line for line in lines)
        assert uniform_spacing_found or call_content.count("\n") == 0  # Exception for small datasets

    def test_available_tests_group_by_cluster_four_per_line(
        self, cli_runner: CliRunner, mock_sync_apis: Mock, sample_test_collections: api_models.TestCollections
    ) -> None:
        """Test --group-by-cluster flag shows 4 elements per line within clusters."""
        # Arrange
        api = mock_sync_apis.test_collections_api.read_test_collections_api_v1_test_collections__get
        api.return_value = sample_test_collections

        with patch("th_cli.commands.available_tests.SyncApis", return_value=mock_sync_apis):
            with patch("click.echo_via_pager") as mock_pager:
                # Act
                result = cli_runner.invoke(available_tests, ["--group-by-cluster"])

        # Assert
        assert result.exit_code == 0
        # Should have called echo_via_pager
        mock_pager.assert_called_once()
        # Check that content includes cluster headers and organized content
        call_content = mock_pager.call_args[0][0]  # First argument (content)
        assert "ACE:" in call_content
        assert "CC:" in call_content

    def test_available_tests_with_pagination_mock(
        self, cli_runner: CliRunner, mock_sync_apis: Mock, sample_test_collections: api_models.TestCollections
    ) -> None:
        """Test available_tests command uses echo_via_pager."""
        # Arrange
        api = mock_sync_apis.test_collections_api.read_test_collections_api_v1_test_collections__get
        api.return_value = sample_test_collections

        with patch("th_cli.commands.available_tests.SyncApis", return_value=mock_sync_apis):
            with patch("click.echo_via_pager") as mock_pager:
                # Act
                result = cli_runner.invoke(available_tests, ["--compact"])

        # Assert
        assert result.exit_code == 0
        # Should have called echo_via_pager
        mock_pager.assert_called_once()
        # Check that correct content was passed to pager
        call_content = mock_pager.call_args[0][0]  # First argument (content)
        assert "TC-ACE-1.1" in call_content
        assert "TC-ACE-1.2" in call_content
        assert "TC-CC-1.1" in call_content

    def test_available_tests_echo_via_pager_behavior(
        self, cli_runner: CliRunner, mock_sync_apis: Mock, sample_test_collections: api_models.TestCollections
    ) -> None:
        """Test that echo_via_pager is called for all custom formatting options."""
        # Arrange
        api = mock_sync_apis.test_collections_api.read_test_collections_api_v1_test_collections__get
        api.return_value = sample_test_collections

        with patch("th_cli.commands.available_tests.SyncApis", return_value=mock_sync_apis):
            with patch("click.echo_via_pager") as mock_pager:
                # Test different formatting options
                for args in [["--compact"], ["--group-by-cluster"], []]:
                    mock_pager.reset_mock()
                    # Act
                    result = cli_runner.invoke(available_tests, args)

                    # Assert
                    assert result.exit_code == 0
                    mock_pager.assert_called_once()

    def test_available_tests_cluster_detailed_info(
        self, cli_runner: CliRunner, mock_sync_apis: Mock, sample_test_collections: api_models.TestCollections
    ) -> None:
        """Test --cluster flag shows detailed information."""
        # Arrange
        api = mock_sync_apis.test_collections_api.read_test_collections_api_v1_test_collections__get
        api.return_value = sample_test_collections

        with patch("th_cli.commands.available_tests.SyncApis", return_value=mock_sync_apis):
            with patch("click.echo_via_pager") as mock_pager:
                # Act
                result = cli_runner.invoke(available_tests, ["--cluster", "ACE"])

        # Assert
        assert result.exit_code == 0
        mock_pager.assert_called_once()
        # Check that detailed content is displayed
        call_content = mock_pager.call_args[0][0]  # First argument (content)
        assert "Test Cases for Cluster: ACE" in call_content
        assert "ID:" in call_content
        assert "Title:" in call_content
        assert "Description:" in call_content
        assert "Collection:" in call_content
        assert "Suite:" in call_content
        assert "Total test cases found:" in call_content


def _collections_with_parameters() -> api_models.TestCollections:
    """Collections where only some test cases accept parameters."""

    def case(public_id: str, parameters: list | None) -> api_models.TestCase:
        return api_models.TestCase(
            metadata=api_models.TestMetadata(
                public_id=public_id, version="1.0", title=f"Title {public_id}", description="Description"
            ),
            parameters=parameters,
        )

    return api_models.TestCollections(
        test_collections={
            "SDK Tests": api_models.TestCollection(
                name="SDK Tests",
                path="/path/to/tests",
                test_suites={
                    "Suite": api_models.TestSuite(
                        metadata=api_models.TestMetadata(
                            public_id="Suite", version="1.0", title="Suite", description="Suite"
                        ),
                        test_cases={
                            "TC-ACE-1.1": case(
                                "TC-ACE-1.1",
                                [
                                    api_models.TestParameter(name="nodeId", default=305419896, type="node_id"),
                                    api_models.TestParameter(name="label", default="abc", type="string"),
                                    api_models.TestParameter(name="PIXIT.NO_DEFAULT"),
                                ],
                            ),
                            "TC-ACE-1.2": case("TC-ACE-1.2", []),
                            "TC-CC-1.1": case(
                                "TC-CC-1.1",
                                [api_models.TestParameter(name="PIXIT.FLAG", default=False, type="bool")],
                            ),
                            # A backend without the field sends no parameters at all
                            "TC-CC-1.2": case("TC-CC-1.2", None),
                        },
                    )
                },
            )
        }
    )


@pytest.mark.unit
@pytest.mark.cli
class TestAvailableTestsParameters:
    """Tests for the --parameters option of available-tests."""

    def _invoke(self, cli_runner: CliRunner, mock_sync_apis: Mock, args: list[str]) -> str:
        api = mock_sync_apis.test_collections_api.read_test_collections_api_v1_test_collections__get
        api.return_value = _collections_with_parameters()
        with patch("th_cli.commands.available_tests.SyncApis", return_value=mock_sync_apis):
            result = cli_runner.invoke(available_tests, args)
        assert result.exit_code == 0, result.output
        return result.output

    def test_lists_name_type_and_default_of_tests_with_parameters(
        self, cli_runner: CliRunner, mock_sync_apis: Mock
    ) -> None:
        output = self._invoke(cli_runner, mock_sync_apis, ["--parameters"])

        assert "TC-ACE-1.1  Title TC-ACE-1.1" in output
        assert "nodeId" in output and "node_id" in output and "default: 305419896" in output
        # Strings are quoted and booleans are JSON, so they can be copied into a test_parameters file
        assert 'default: "abc"' in output
        assert "PIXIT.FLAG" in output and "default: false" in output
        # No type and no default are shown as "-"
        assert re.search(r"PIXIT\.NO_DEFAULT\s+-\s+default: -", output)
        assert "Test cases with parameters: 2 of 4" in output

    def test_leaves_out_tests_without_parameters(self, cli_runner: CliRunner, mock_sync_apis: Mock) -> None:
        output = self._invoke(cli_runner, mock_sync_apis, ["--parameters"])

        assert "TC-ACE-1.2" not in output
        assert "TC-CC-1.2" not in output

    def test_combines_with_cluster_filter(self, cli_runner: CliRunner, mock_sync_apis: Mock) -> None:
        output = self._invoke(cli_runner, mock_sync_apis, ["--parameters", "--cluster", "cc"])

        assert "TC-CC-1.1" in output
        assert "TC-ACE-1.1" not in output
        assert "Test cases with parameters for cluster CC: 1 of 2" in output

    def test_message_when_no_test_has_parameters(self, cli_runner: CliRunner, mock_sync_apis: Mock) -> None:
        output = self._invoke(cli_runner, mock_sync_apis, ["--parameters", "--cluster", "NOSUCH"])

        assert "No test cases with parameters found for cluster NOSUCH." in output

    def test_json_output_includes_parameters(self, cli_runner: CliRunner, mock_sync_apis: Mock) -> None:
        output = self._invoke(cli_runner, mock_sync_apis, ["--json"])

        assert '"parameters"' in output
        assert '"PIXIT.FLAG"' in output

    def test_extract_test_cases_handles_missing_parameters(self) -> None:
        test_cases = {tc["id"]: tc for tc in _extract_test_cases(_collections_with_parameters())}

        # Not sent by the backend: unknown, which is not the same as a test that takes none
        assert test_cases["TC-CC-1.2"]["parameters"] is None
        assert test_cases["TC-CC-1.1"]["parameters"] == [
            {"name": "PIXIT.FLAG", "type": "bool", "default": False, "description": None, "required": None}
        ]

    def test_tests_list_shows_parameters_of_the_selected_tests(
        self, cli_runner: CliRunner, mock_sync_apis: Mock
    ) -> None:
        output = self._invoke(cli_runner, mock_sync_apis, ["--parameters", "--tests-list", "tc_cc_1_1"])

        assert "TC-CC-1.1" in output
        assert "PIXIT.FLAG" in output
        assert "TC-ACE-1.1" not in output

    def test_tests_list_names_selected_tests_without_parameters(
        self, cli_runner: CliRunner, mock_sync_apis: Mock
    ) -> None:
        output = self._invoke(cli_runner, mock_sync_apis, ["--parameters", "-t", "TC-ACE-1.1,TC-ACE-1.2"])

        assert "nodeId" in output
        assert "No parameters: TC-ACE-1.2" in output

        only_empty = self._invoke(cli_runner, mock_sync_apis, ["--parameters", "-t", "TC-ACE-1.2"])
        assert "No parameters: TC-ACE-1.2" in only_empty

    def test_tests_list_reports_unmatched_ids(self, cli_runner: CliRunner, mock_sync_apis: Mock) -> None:
        output = self._invoke(cli_runner, mock_sync_apis, ["--parameters", "-t", "TC-CC-1.1,TC-NOPE-9.9"])

        assert "No matching test case found for: TC-NOPE-9.9" in output
        assert "PIXIT.FLAG" in output

    def test_tests_list_fails_when_nothing_matches(self, cli_runner: CliRunner, mock_sync_apis: Mock) -> None:
        api = mock_sync_apis.test_collections_api.read_test_collections_api_v1_test_collections__get
        api.return_value = _collections_with_parameters()
        with patch("th_cli.commands.available_tests.SyncApis", return_value=mock_sync_apis):
            result = cli_runner.invoke(available_tests, ["--parameters", "-t", "TC-NOPE-9.9"])

        assert result.exit_code != 0
        assert "No matching test case found for: TC-NOPE-9.9" in result.output

    def test_tests_list_alone_shows_test_details(self, cli_runner: CliRunner, mock_sync_apis: Mock) -> None:
        output = self._invoke(cli_runner, mock_sync_apis, ["-t", "TC-ACE-1.1"])

        assert "Selected Test Cases" in output
        assert "ID: TC-ACE-1.1" in output
        assert "TC-CC-1.1" not in output

    def test_test_cases_are_sorted_by_number_not_by_text(self) -> None:
        def case(public_id: str) -> api_models.TestCase:
            return api_models.TestCase(
                metadata=api_models.TestMetadata(public_id=public_id, version="1", title=public_id, description="d")
            )

        ids = ["TC-ACE-1.10", "TC_ACE_1_2", "TC-ACE-1.1", "TC-ACE-2.1", "TC-ABC-9.9"]
        collections = api_models.TestCollections(
            test_collections={
                "C": api_models.TestCollection(
                    name="C",
                    path="/p",
                    test_suites={
                        "S": api_models.TestSuite(
                            metadata=api_models.TestMetadata(public_id="S", version="1", title="S", description="d"),
                            test_cases={i: case(i) for i in ids},
                        )
                    },
                )
            }
        )

        assert [tc["id"] for tc in _extract_test_cases(collections)] == [
            "TC-ABC-9.9",
            "TC-ACE-1.1",
            "TC_ACE_1_2",
            "TC-ACE-1.10",
            "TC-ACE-2.1",
        ]

    def test_short_parameters_output_is_printed_without_the_pager(
        self, cli_runner: CliRunner, mock_sync_apis: Mock
    ) -> None:
        api = mock_sync_apis.test_collections_api.read_test_collections_api_v1_test_collections__get
        api.return_value = _collections_with_parameters()
        with (
            patch("th_cli.commands.available_tests.SyncApis", return_value=mock_sync_apis),
            patch("click.echo_via_pager") as mock_pager,
        ):
            result = cli_runner.invoke(available_tests, ["--parameters", "-t", "TC-ACE-1.2"])

        assert result.exit_code == 0
        assert "No parameters: TC-ACE-1.2" in result.output
        mock_pager.assert_not_called()

    def test_long_parameters_output_still_uses_the_pager(self, cli_runner: CliRunner, mock_sync_apis: Mock) -> None:
        api = mock_sync_apis.test_collections_api.read_test_collections_api_v1_test_collections__get
        api.return_value = _collections_with_parameters()
        with (
            patch("th_cli.commands.available_tests.SyncApis", return_value=mock_sync_apis),
            patch("th_cli.commands.available_tests.shutil.get_terminal_size", return_value=Mock(lines=5)),
            patch("click.echo_via_pager") as mock_pager,
        ):
            cli_runner.invoke(available_tests, ["--parameters"])

        mock_pager.assert_called_once()


def _mixed_collections() -> api_models.TestCollections:
    """A YAML and a Python test, each in a collection named like the real ones."""

    def case(public_id: str, parameters: list) -> api_models.TestCase:
        return api_models.TestCase(
            metadata=api_models.TestMetadata(public_id=public_id, version="1", title=public_id, description="d"),
            parameters=parameters,
        )

    def collection(name: str, suite: str, cases: dict) -> api_models.TestCollection:
        return api_models.TestCollection(
            name=name,
            path="/p",
            test_suites={
                suite: api_models.TestSuite(
                    metadata=api_models.TestMetadata(public_id=suite, version="1", title=suite, description="d"),
                    test_cases=cases,
                )
            },
        )

    param = api_models.TestParameter
    return api_models.TestCollections(
        test_collections={
            "SDK YAML Tests": collection(
                "SDK YAML Tests",
                "FirstChipToolSuite",
                {
                    "TC-ACE-1.1": case(
                        "TC-ACE-1.1",
                        [
                            param(name="nodeId", default=305414945, type="int"),
                            param(name="cluster", default="Access Control", type="string"),
                            param(name="no_default"),
                        ],
                    )
                },
            ),
            "SDK Python Tests": collection(
                "SDK Python Tests",
                "Python Testing Suite - No auto commissioning",
                {
                    "TC_X_1_1": case(
                        "TC_X_1_1",
                        [
                            param(name="PIXIT.A", default=False, type="bool"),
                            param(name="PIXIT.B", default=3, type="int"),
                            param(name="PIXIT.C", default=7, type="int"),
                            param(name="PIXIT.J", default=[1], type="json"),
                        ],
                    )
                },
            ),
        }
    )


@pytest.mark.unit
@pytest.mark.cli
class TestAvailableTestsParametersProjectConfig:
    """The suite of each test and how to set its parameters in the project config."""

    def _output(self, cli_runner: CliRunner, mock_sync_apis: Mock, args: list[str]) -> str:
        api = mock_sync_apis.test_collections_api.read_test_collections_api_v1_test_collections__get
        api.return_value = _mixed_collections()
        with patch("th_cli.commands.available_tests.SyncApis", return_value=mock_sync_apis):
            result = cli_runner.invoke(available_tests, args)
        assert result.exit_code == 0, result.output
        return result.output

    def test_shows_collection_and_suite_of_each_test(self, cli_runner: CliRunner, mock_sync_apis: Mock) -> None:
        output = self._output(cli_runner, mock_sync_apis, ["--parameters"])

        assert "Collection: SDK YAML Tests" in output
        assert "Suite:      FirstChipToolSuite" in output
        assert "Collection: SDK Python Tests" in output
        assert "Suite:      Python Testing Suite - No auto commissioning" in output

    def test_project_config_snippet_for_yaml_and_python_tests(
        self, cli_runner: CliRunner, mock_sync_apis: Mock
    ) -> None:
        output = self._output(
            cli_runner, mock_sync_apis, ["--parameters", "--show-example", "-t", "TC-ACE-1.1,TC_X_1_1"]
        )

        # YAML parameters are keys of their own; Python ones go through the typed runner arguments
        snippet = json.loads(output[output.index("{") : output.rindex("}") + 1])
        assert snippet == {
            "test_parameters": {
                "nodeId": 305414945,
                "cluster": "Access Control",
                "bool-arg": "PIXIT.A:false",
                "int-arg": "PIXIT.B:3 PIXIT.C:7",
            }
        }
        # Parameters that cannot be given a value are named instead
        assert "Not included, set them yourself: PIXIT.J, no_default" in output

    def test_no_project_config_example_unless_asked(self, cli_runner: CliRunner, mock_sync_apis: Mock) -> None:
        for args in (["--parameters"], ["--parameters", "-t", "TC-ACE-1.1,TC_X_1_1"]):
            assert "Project config" not in self._output(cli_runner, mock_sync_apis, args)

    def test_show_example_implies_parameters(self, cli_runner: CliRunner, mock_sync_apis: Mock) -> None:
        output = self._output(cli_runner, mock_sync_apis, ["--show-example", "-t", "TC-ACE-1.1"])

        assert output.startswith("Test Case Parameters")
        assert "Project config example" in output

    def test_notices_are_printed_together_before_the_summary(self, cli_runner: CliRunner, mock_sync_apis: Mock) -> None:
        collections = _collections_with_parameters()
        api = mock_sync_apis.test_collections_api.read_test_collections_api_v1_test_collections__get
        api.return_value = collections
        with patch("th_cli.commands.available_tests.SyncApis", return_value=mock_sync_apis):
            result = cli_runner.invoke(available_tests, ["--parameters", "-t", "TC-ACE-1.1,TC-ACE-1.2,TC-NOPE-9.9"])

        lines = result.output.splitlines()
        assert lines[0] == "Test Case Parameters"  # nothing above the title
        unmatched = lines.index("No matching test case found for: TC-NOPE-9.9")
        assert lines[unmatched + 1] == "No parameters: TC-ACE-1.2"
        assert lines[unmatched + 2].startswith("Test cases with parameters:")

    def test_output_is_colored_on_a_terminal(self, cli_runner: CliRunner, mock_sync_apis: Mock) -> None:
        api = mock_sync_apis.test_collections_api.read_test_collections_api_v1_test_collections__get
        api.return_value = _mixed_collections()
        set_colors_enabled(True)  # the tests turn colors off by default
        try:
            with patch("th_cli.commands.available_tests.SyncApis", return_value=mock_sync_apis):
                result = cli_runner.invoke(
                    available_tests, ["--parameters", "--show-example", "-t", "TC-ACE-1.1"], color=True
                )
        finally:
            set_colors_enabled(False)

        assert result.exit_code == 0
        assert "\x1b[" in result.output
        # The text is all there, only wrapped in color codes
        plain = click.unstyle(result.output)
        assert "Collection: SDK YAML Tests" in plain
        assert "Test cases with parameters: 1 of 1" in plain
        assert '"test_parameters"' in plain

    def test_output_has_no_colors_when_disabled(self, cli_runner: CliRunner, mock_sync_apis: Mock) -> None:
        api = mock_sync_apis.test_collections_api.read_test_collections_api_v1_test_collections__get
        api.return_value = _mixed_collections()
        set_colors_enabled(False)
        with patch("th_cli.commands.available_tests.SyncApis", return_value=mock_sync_apis):
            result = cli_runner.invoke(available_tests, ["--parameters", "-t", "TC-ACE-1.1"], color=True)

        assert result.exit_code == 0
        assert "\x1b[" not in result.output

    def test_output_is_plain_when_piped(self, cli_runner: CliRunner, mock_sync_apis: Mock) -> None:
        api = mock_sync_apis.test_collections_api.read_test_collections_api_v1_test_collections__get
        api.return_value = _mixed_collections()
        set_colors_enabled(True)
        try:
            with patch("th_cli.commands.available_tests.SyncApis", return_value=mock_sync_apis):
                result = cli_runner.invoke(available_tests, ["--parameters", "-t", "TC-ACE-1.1"])  # not a terminal
        finally:
            set_colors_enabled(False)

        assert result.exit_code == 0
        assert "\x1b[" not in result.output

    def test_title_is_shown_only_when_it_differs_from_the_id(self, cli_runner: CliRunner, mock_sync_apis: Mock) -> None:
        def case(public_id: str, title: str) -> api_models.TestCase:
            return api_models.TestCase(
                metadata=api_models.TestMetadata(public_id=public_id, version="1", title=title, description="d"),
                parameters=[api_models.TestParameter(name="p", default=1, type="int")],
            )

        cases = {
            "TC-ACE-1.1": case("TC-ACE-1.1", "TC-ACE-1.1"),  # YAML: the title is the ID
            "TC_ACE_2_1": case("TC_ACE_2_1", "TC-ACE-2.1"),  # Python: the same name, other separators
            "TC-CC-1.1": case("TC-CC-1.1", "Color Control test"),  # a real title
        }
        collections = api_models.TestCollections(
            test_collections={
                "SDK YAML Tests": api_models.TestCollection(
                    name="SDK YAML Tests",
                    path="/p",
                    test_suites={
                        "S": api_models.TestSuite(
                            metadata=api_models.TestMetadata(public_id="S", version="1", title="S", description="d"),
                            test_cases=cases,
                        )
                    },
                )
            }
        )
        api = mock_sync_apis.test_collections_api.read_test_collections_api_v1_test_collections__get
        api.return_value = collections
        with patch("th_cli.commands.available_tests.SyncApis", return_value=mock_sync_apis):
            result = cli_runner.invoke(available_tests, ["--parameters"])

        lines = result.output.splitlines()
        assert "TC-ACE-1.1" in lines
        assert "TC_ACE_2_1" in lines
        assert "TC-CC-1.1  Color Control test" in lines

    def test_output_starts_with_a_title_and_labels_the_config_as_an_example(
        self, cli_runner: CliRunner, mock_sync_apis: Mock
    ) -> None:
        output = self._output(cli_runner, mock_sync_apis, ["--parameters", "--show-example", "-t", "TC-ACE-1.1"])

        assert output.splitlines()[0] == "Test Case Parameters"
        assert "Project config example (test_parameters, with the defaults as values):" in output

    def test_title_names_the_cluster_when_filtering(self, cli_runner: CliRunner, mock_sync_apis: Mock) -> None:
        output = self._output(cli_runner, mock_sync_apis, ["--parameters", "--cluster", "ace"])

        assert output.splitlines()[0] == "Test Case Parameters - Cluster ACE"


def _case(public_id: str, parameters: list | None) -> api_models.TestCase:
    """A test case. parameters=None leaves the field out, like a backend that does not send it."""
    metadata = api_models.TestMetadata(public_id=public_id, version="1", title=public_id, description="d")
    if parameters is None:
        return api_models.TestCase(metadata=metadata)
    return api_models.TestCase(metadata=metadata, parameters=parameters)


def _collections(collection_name: str, cases: dict) -> api_models.TestCollections:
    return api_models.TestCollections(
        test_collections={
            collection_name: api_models.TestCollection(
                name=collection_name,
                path="/p",
                test_suites={
                    "S": api_models.TestSuite(
                        metadata=api_models.TestMetadata(public_id="S", version="1", title="S", description="d"),
                        test_cases=cases,
                    )
                },
            )
        }
    )


@pytest.mark.unit
@pytest.mark.cli
class TestAvailableTestsReviewFixes:
    """Edge cases found in review of --parameters, --tests-list and --show-example."""

    def _run(self, cli_runner: CliRunner, mock_sync_apis: Mock, collections: Any, args: list[str]) -> Any:
        api = mock_sync_apis.test_collections_api.read_test_collections_api_v1_test_collections__get
        api.return_value = collections
        with patch("th_cli.commands.available_tests.SyncApis", return_value=mock_sync_apis):
            return cli_runner.invoke(available_tests, args)

    def test_group_by_cluster_sorts_by_number(self, cli_runner: CliRunner, mock_sync_apis: Mock) -> None:
        cases = {i: _case(i, []) for i in ("TC-ACE-1.10", "TC-ACE-1.2", "TC-ACE-1.1")}
        result = self._run(cli_runner, mock_sync_apis, _collections("SDK YAML Tests", cases), ["--group-by-cluster"])

        ids = result.output.split()
        assert ids.index("TC-ACE-1.1") < ids.index("TC-ACE-1.2") < ids.index("TC-ACE-1.10")

    @pytest.mark.parametrize("extra", [["--parameters"], ["--show-example"], ["-t", "TC-ACE-1.1"]])
    def test_json_cannot_be_combined_with_the_text_views(
        self, cli_runner: CliRunner, mock_sync_apis: Mock, extra: list[str]
    ) -> None:
        collections = _collections("SDK YAML Tests", {"TC-ACE-1.1": _case("TC-ACE-1.1", [])})
        result = self._run(cli_runner, mock_sync_apis, collections, ["--json", *extra])

        assert result.exit_code != 0
        assert "--json cannot be combined" in result.output

    @pytest.mark.parametrize("value", ["", " ", ",", " , "])
    def test_empty_tests_list_is_rejected(self, cli_runner: CliRunner, mock_sync_apis: Mock, value: str) -> None:
        collections = _collections("SDK YAML Tests", {"TC-ACE-1.1": _case("TC-ACE-1.1", [])})
        result = self._run(cli_runner, mock_sync_apis, collections, ["--parameters", "-t", value])

        assert result.exit_code != 0
        assert "--tests-list contains no test case IDs" in result.output

    def test_backend_without_parameters_is_not_reported_as_no_parameters(
        self, cli_runner: CliRunner, mock_sync_apis: Mock
    ) -> None:
        old_backend = _collections("SDK YAML Tests", {"TC-ACE-1.1": _case("TC-ACE-1.1", None)})
        result = self._run(cli_runner, mock_sync_apis, old_backend, ["--parameters", "-t", "TC-ACE-1.1"])

        assert result.exit_code != 0
        assert "did not send the parameters" in result.output
        assert "No parameters" not in result.output

    def test_example_leaves_out_python_values_with_spaces_or_empty(
        self, cli_runner: CliRunner, mock_sync_apis: Mock
    ) -> None:
        param = api_models.TestParameter
        cases = {
            "TC_X_1_1": _case(
                "TC_X_1_1",
                [
                    param(name="with_space", default="Access Control", type="string"),
                    param(name="empty", default="", type="string"),
                    param(name="plain", default="wifipaf", type="string"),
                ],
            )
        }
        result = self._run(
            cli_runner, mock_sync_apis, _collections("SDK Python Tests", cases), ["--show-example", "-t", "TC_X_1_1"]
        )

        snippet = json.loads(result.output[result.output.index("{") : result.output.rindex("}") + 1])
        assert snippet == {"test_parameters": {"string-arg": "plain:wifipaf"}}
        assert "Not included, set them yourself: empty, with_space" in result.output

    def test_example_discloses_conflicting_defaults(self, cli_runner: CliRunner, mock_sync_apis: Mock) -> None:
        param = api_models.TestParameter
        cases = {
            "TC-ACE-1.1": _case("TC-ACE-1.1", [param(name="endpoint", default=0, type="int")]),
            "TC-ACE-1.2": _case("TC-ACE-1.2", [param(name="endpoint", default=1, type="int")]),
            "TC-ACE-1.3": _case("TC-ACE-1.3", [param(name="endpoint", default=0, type="int")]),
        }
        result = self._run(
            cli_runner,
            mock_sync_apis,
            _collections("SDK YAML Tests", cases),
            ["--show-example", "-t", "TC-ACE-1.1,TC-ACE-1.2,TC-ACE-1.3"],
        )

        snippet = json.loads(result.output[result.output.index("{") : result.output.rindex("}") + 1])
        assert snippet == {"test_parameters": {"endpoint": 0}}  # the first default is used
        assert "Conflicting defaults, the first one is used: endpoint (TC-ACE-1.1=0, TC-ACE-1.2=1)" in result.output

    def test_example_has_no_conflict_notice_when_defaults_agree(
        self, cli_runner: CliRunner, mock_sync_apis: Mock
    ) -> None:
        param = api_models.TestParameter
        cases = {
            "TC-ACE-1.1": _case("TC-ACE-1.1", [param(name="endpoint", default=0, type="int")]),
            "TC-ACE-1.2": _case("TC-ACE-1.2", [param(name="endpoint", default=0, type="int")]),
        }
        result = self._run(
            cli_runner,
            mock_sync_apis,
            _collections("SDK YAML Tests", cases),
            ["--show-example", "-t", "TC-ACE-1.1,TC-ACE-1.2"],
        )

        assert "Conflicting defaults" not in result.output


@pytest.mark.unit
@pytest.mark.cli
class TestAvailableTestsDeclaredParameters:
    """Parameters that a Python test declares with the SDK's @pixit have a description and a required flag."""

    def _declared(self) -> Any:
        param = api_models.TestParameter
        cases = {
            "TC_MESS_3_2": _case(
                "TC_MESS_3_2",
                [
                    param(
                        name="short_audio_uri",
                        type="string",
                        description="URI of an audio resource",
                        required=True,
                    ),
                    param(
                        name="audio_timeout_sec",
                        type="int",
                        default=60,
                        description="Seconds to wait for each event",
                        required=False,
                    ),
                    param(name="scanned", type="int", default=3),  # found by the scan: no description
                ],
            )
        }
        return _collections("SDK Python Tests", cases)

    def _run(self, cli_runner: CliRunner, mock_sync_apis: Mock, args: list[str]) -> str:
        api = mock_sync_apis.test_collections_api.read_test_collections_api_v1_test_collections__get
        api.return_value = self._declared()
        with patch("th_cli.commands.available_tests.SyncApis", return_value=mock_sync_apis):
            result = cli_runner.invoke(available_tests, args)
        assert result.exit_code == 0, result.output
        return result.output

    def test_listing_shows_required_and_the_description(self, cli_runner: CliRunner, mock_sync_apis: Mock) -> None:
        lines = self._run(cli_runner, mock_sync_apis, ["--parameters", "-t", "TC_MESS_3_2"]).splitlines()

        required = next(i for i, line in enumerate(lines) if "short_audio_uri" in line)
        assert lines[required].rstrip().endswith("required")
        assert lines[required + 1].strip() == "URI of an audio resource"

        optional = next(i for i, line in enumerate(lines) if "audio_timeout_sec" in line)
        assert "required" not in lines[optional]
        assert "default: 60" in lines[optional]
        assert lines[optional + 1].strip() == "Seconds to wait for each event"

        scanned = next(i for i, line in enumerate(lines) if " scanned " in line)
        assert "required" not in lines[scanned]
        assert not lines[scanned + 1].strip() or "default" not in lines[scanned + 1]  # no description line

    def test_example_names_the_required_parameters_apart(self, cli_runner: CliRunner, mock_sync_apis: Mock) -> None:
        output = self._run(cli_runner, mock_sync_apis, ["--show-example", "-t", "TC_MESS_3_2"])

        snippet = json.loads(output[output.index("{") : output.rindex("}") + 1])
        assert snippet == {"test_parameters": {"int-arg": "audio_timeout_sec:60 scanned:3"}}
        assert "Required, the test fails without them, set them yourself: short_audio_uri" in output
        assert "Not included" not in output  # the only parameter left out is the required one
