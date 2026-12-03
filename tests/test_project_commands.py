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
"""Tests for the project commands (create, delete, list, update, export, import)."""

import json
from pathlib import Path
from unittest.mock import Mock, patch

import httpx
import pytest
from click.testing import CliRunner

from th_cli.api_lib_autogen import models as api_models
from th_cli.api_lib_autogen.exceptions import ResponseHandlingException, UnexpectedResponse
from th_cli.commands.project import PROJECT_LOGS_TIMEOUT, project


@pytest.mark.unit
@pytest.mark.cli
class TestCreateProjectCommand:
    """Test cases for the create_project command."""

    def test_create_project_success_with_default_config(
        self, cli_runner: CliRunner, mock_sync_apis: Mock, mock_api_client: Mock, sample_project: api_models.Project
    ) -> None:
        """Test successful project creation with default configuration."""
        # Arrange
        default_config = {
            "network": {
                "wifi": {"ssid": "default", "password": "default"},
                "thread": {"operational_dataset_hex": "default"},
            },
            "dut_config": {
                "pairing_mode": "ble-wifi",
                "setup_code": "20202021",
                "discriminator": "3840",
                "trace_log": False,
            },
        }
        mock_sync_apis.projects_api.default_config_api_v1_projects_default_config_get.return_value = default_config
        mock_sync_apis.projects_api.create_project_api_v1_projects__post.return_value = sample_project

        with patch("th_cli.commands.project.get_client", return_value=mock_api_client):
            with patch("th_cli.commands.project.SyncApis", return_value=mock_sync_apis):
                # Act
                result = cli_runner.invoke(project, ["create", "--name", "Test Project"])

        # Assert
        assert result.exit_code == 0
        assert "Project 'Test Project' created with ID 1" in result.output
        mock_sync_apis.projects_api.default_config_api_v1_projects_default_config_get.assert_called_once()
        mock_sync_apis.projects_api.create_project_api_v1_projects__post.assert_called_once()
        mock_api_client.close.assert_called_once()

    def test_create_project_success_with_custom_config(
        self, cli_runner: CliRunner, mock_sync_apis: Mock, sample_project: api_models.Project, mock_project_config: Path
    ) -> None:
        """Test successful project creation with custom configuration file."""
        # Arrange
        default_config = {
            "network": {
                "wifi": {"ssid": "default", "password": "default"},
                "thread": {"operational_dataset_hex": "default"},
            },
            "dut_config": {
                "pairing_mode": "ble-wifi",
                "setup_code": "20202021",
                "discriminator": "3840",
                "trace_log": False,
            },
        }
        mock_sync_apis.projects_api.default_config_api_v1_projects_default_config_get.return_value = default_config
        mock_sync_apis.projects_api.create_project_api_v1_projects__post.return_value = sample_project

        with patch("th_cli.commands.project.SyncApis", return_value=mock_sync_apis):
            # Act
            result = cli_runner.invoke(
                project, ["create", "--name", "Test Project", "--config", str(mock_project_config)]
            )

        # Assert
        assert result.exit_code == 0
        assert "Project 'Test Project' created with ID 1" in result.output

    def test_create_project_config_file_not_found(
        self,
        cli_runner: CliRunner,
        mock_sync_apis: Mock,
    ) -> None:
        """Test project creation with non-existent config file."""
        # Arrange
        default_config = {
            "network": {
                "wifi": {"ssid": "default", "password": "default"},
                "thread": {"operational_dataset_hex": "default"},
            },
            "dut_config": {
                "pairing_mode": "ble-wifi",
                "setup_code": "20202021",
                "discriminator": "3840",
                "trace_log": False,
            },
        }
        mock_sync_apis.projects_api.default_config_api_v1_projects_default_config_get.return_value = default_config

        with patch("th_cli.commands.project.SyncApis", return_value=mock_sync_apis):
            # Act
            result = cli_runner.invoke(project, ["create", "--name", "Test Project", "--config", "nonexistent.json"])

        # Assert
        assert result.exit_code == 1
        assert "File not found: nonexistent.json" in result.output

    def test_create_project_invalid_json_config(
        self, cli_runner: CliRunner, mock_sync_apis: Mock, temp_dir: Path
    ) -> None:
        """Test project creation with invalid JSON in config file."""
        # Arrange
        invalid_config_file = temp_dir / "invalid.json"
        invalid_config_file.write_text("{ invalid json content")

        default_config = {
            "network": {
                "wifi": {"ssid": "default", "password": "default"},
                "thread": {"operational_dataset_hex": "default"},
            },
            "dut_config": {
                "pairing_mode": "ble-wifi",
                "setup_code": "20202021",
                "discriminator": "3840",
                "trace_log": False,
            },
        }
        mock_sync_apis.projects_api.default_config_api_v1_projects_default_config_get.return_value = default_config

        with patch("th_cli.commands.project.SyncApis", return_value=mock_sync_apis):
            # Act
            result = cli_runner.invoke(
                project, ["create", "--name", "Test Project", "--config", str(invalid_config_file)]
            )

        # Assert
        assert result.exit_code == 1
        assert "Invalid JSON in config file" in result.output

    def test_create_project_api_error(
        self,
        cli_runner: CliRunner,
        mock_sync_apis: Mock,
    ) -> None:
        """Test project creation with API error."""
        # Arrange
        default_config = {
            "network": {
                "wifi": {"ssid": "default", "password": "default"},
                "thread": {"operational_dataset_hex": "default"},
            },
            "dut_config": {
                "pairing_mode": "ble-wifi",
                "setup_code": "20202021",
                "discriminator": "3840",
                "trace_log": False,
            },
        }
        mock_sync_apis.projects_api.default_config_api_v1_projects_default_config_get.return_value = default_config

        api_exception = UnexpectedResponse(
            status_code=400,
            content=b"Bad Request",
        )
        mock_sync_apis.projects_api.create_project_api_v1_projects__post.side_effect = api_exception

        with patch("th_cli.commands.project.SyncApis", return_value=mock_sync_apis):
            # Act
            result = cli_runner.invoke(project, ["create", "--name", "Test Project"])

        # Assert
        assert result.exit_code == 1
        assert "Error: Failed to create project 'Test Project' (Status: 400) - Bad Request" in result.output

    def test_create_project_help_message(self, cli_runner: CliRunner) -> None:
        """Test the help message for create_project command."""
        # Act
        result = cli_runner.invoke(project, ["create", "--help"])

        # Assert
        assert result.exit_code == 0
        assert "Create" in result.output
        assert "--name" in result.output
        assert "--config" in result.output


@pytest.mark.unit
@pytest.mark.cli
class TestDeleteProjectCommand:
    """Test cases for the delete_project command."""

    def test_delete_project_success_with_yes_flag(
        self,
        cli_runner: CliRunner,
        mock_sync_apis: Mock,
    ) -> None:
        """Test successful project deletion with --yes flag."""
        # Arrange
        mock_sync_apis.projects_api.delete_project_api_v1_projects__id__delete.return_value = None

        with patch("th_cli.commands.project.SyncApis", return_value=mock_sync_apis):
            # Act
            result = cli_runner.invoke(project, ["delete", "--id", "1", "--yes"])

        # Assert
        assert result.exit_code == 0
        assert "Project 1 was deleted." in result.output
        mock_sync_apis.projects_api.delete_project_api_v1_projects__id__delete.assert_called_once_with(id=1)

    def test_delete_project_success_with_confirmation(
        self,
        cli_runner: CliRunner,
        mock_sync_apis: Mock,
    ) -> None:
        """Test successful project deletion with user confirmation."""
        # Arrange
        mock_sync_apis.projects_api.delete_project_api_v1_projects__id__delete.return_value = None

        with patch("th_cli.commands.project.SyncApis", return_value=mock_sync_apis):
            # Act
            result = cli_runner.invoke(project, ["delete", "--id", "1"], input="y\n")

        # Assert
        assert result.exit_code == 0
        assert "Project 1 was deleted." in result.output

    def test_delete_project_abort_on_no_confirmation(
        self,
        cli_runner: CliRunner,
        mock_sync_apis: Mock,
    ) -> None:
        """Test project deletion aborted when user declines confirmation."""
        # Arrange
        with patch("th_cli.commands.project.SyncApis", return_value=mock_sync_apis):
            # Act
            result = cli_runner.invoke(project, ["delete", "--id", "1"], input="n\n")

        # Assert
        assert result.exit_code == 0  # Aborted
        assert "Operation cancelled." in result.output
        mock_sync_apis.projects_api.delete_project_api_v1_projects__id__delete.assert_not_called()

    def test_delete_project_api_error(
        self,
        cli_runner: CliRunner,
        mock_sync_apis: Mock,
    ) -> None:
        """Test project deletion with API error."""
        # Arrange
        api_exception = UnexpectedResponse(
            status_code=404,
            content=b"Not Found",
        )
        mock_sync_apis.projects_api.delete_project_api_v1_projects__id__delete.side_effect = api_exception

        with patch("th_cli.commands.project.SyncApis", return_value=mock_sync_apis):
            # Act
            result = cli_runner.invoke(project, ["delete", "--id", "1", "--yes"])

        # Assert
        assert result.exit_code == 1
        assert "Error: Failed to delete project ID '1' (Status: 404) - Not Found" in result.output

    def test_delete_project_help_message(self, cli_runner: CliRunner) -> None:
        """Test the help message for delete_project command."""
        # Act
        result = cli_runner.invoke(project, ["delete", "--help"])

        # Assert
        assert result.exit_code == 0
        assert "delete" in result.output
        assert "--id" in result.output
        assert "--yes" in result.output


@pytest.mark.unit
@pytest.mark.cli
class TestListProjectsCommand:
    """Test cases for the list_projects command."""

    def test_list_projects_success_all_projects(
        self, cli_runner: CliRunner, mock_sync_apis: Mock, sample_projects: list[api_models.Project]
    ) -> None:
        """Test successful listing of all projects."""
        # Arrange
        mock_sync_apis.projects_api.read_projects_api_v1_projects__get.return_value = sample_projects

        with patch("th_cli.commands.project.SyncApis", return_value=mock_sync_apis):
            # Act
            result = cli_runner.invoke(project, ["list"])

        # Assert
        assert result.exit_code == 0
        assert "ID" in result.output
        assert "Project Name" in result.output
        assert "Updated Time" in result.output
        for sample_project in sample_projects:
            assert str(sample_project.id) in result.output
            assert sample_project.name in result.output

    def test_list_projects_success_specific_project(
        self, cli_runner: CliRunner, mock_sync_apis: Mock, sample_project: api_models.Project
    ) -> None:
        """Test successful listing of a specific project by ID."""
        # Arrange
        mock_sync_apis.projects_api.read_project_api_v1_projects__id__get.return_value = sample_project

        with patch("th_cli.commands.project.SyncApis", return_value=mock_sync_apis):
            # Act
            result = cli_runner.invoke(project, ["list", "--id", "1"])

        # Assert
        assert result.exit_code == 0
        assert str(sample_project.id) in result.output
        assert sample_project.name in result.output
        mock_sync_apis.projects_api.read_project_api_v1_projects__id__get.assert_called_once_with(id=1)

    def test_list_projects_json_output(
        self, cli_runner: CliRunner, mock_sync_apis: Mock, sample_projects: list[api_models.Project]
    ) -> None:
        """Test listing projects with JSON output."""
        # Arrange
        mock_sync_apis.projects_api.read_projects_api_v1_projects__get.return_value = sample_projects

        with patch("th_cli.commands.project.SyncApis", return_value=mock_sync_apis):
            # Act
            result = cli_runner.invoke(project, ["list", "--json"])

        # Assert
        assert result.exit_code == 0
        # Should contain JSON formatted output
        assert '"id":' in result.output
        assert '"name":' in result.output

    def test_list_projects_with_pagination(
        self, cli_runner: CliRunner, mock_sync_apis: Mock, sample_projects: list[api_models.Project]
    ) -> None:
        """Test listing projects with pagination parameters."""
        # Arrange
        mock_sync_apis.projects_api.read_projects_api_v1_projects__get.return_value = sample_projects[:2]

        with patch("th_cli.commands.project.SyncApis", return_value=mock_sync_apis):
            # Act
            result = cli_runner.invoke(project, ["list", "--skip", "0", "--limit", "2"])

        # Assert
        assert result.exit_code == 0
        mock_sync_apis.projects_api.read_projects_api_v1_projects__get.assert_called_once_with(
            archived=False, skip=0, limit=2
        )

    def test_list_projects_archived(
        self, cli_runner: CliRunner, mock_sync_apis: Mock, sample_projects: list[api_models.Project]
    ) -> None:
        """Test listing archived projects."""
        # Arrange
        mock_sync_apis.projects_api.read_projects_api_v1_projects__get.return_value = sample_projects

        with patch("th_cli.commands.project.SyncApis", return_value=mock_sync_apis):
            # Act
            result = cli_runner.invoke(project, ["list", "--archived"])

        # Assert
        assert result.exit_code == 0
        mock_sync_apis.projects_api.read_projects_api_v1_projects__get.assert_called_once_with(
            archived=True, skip=None, limit=None
        )

    def test_list_projects_no_projects_found(
        self,
        cli_runner: CliRunner,
        mock_sync_apis: Mock,
    ) -> None:
        """Test listing projects when no projects are found."""
        # Arrange
        mock_sync_apis.projects_api.read_projects_api_v1_projects__get.return_value = []

        with patch("th_cli.commands.project.SyncApis", return_value=mock_sync_apis):
            # Act
            result = cli_runner.invoke(project, ["list"])

        # Assert
        assert result.exit_code == 1
        assert "Error: Server did not return any project" in result.output

    def test_list_projects_api_error(
        self,
        cli_runner: CliRunner,
        mock_sync_apis: Mock,
    ) -> None:
        """Test listing projects with API error."""
        # Arrange
        api_exception = UnexpectedResponse(
            status_code=500,
            content=b"Internal Server Error",
        )
        mock_sync_apis.projects_api.read_projects_api_v1_projects__get.side_effect = api_exception

        with patch("th_cli.commands.project.SyncApis", return_value=mock_sync_apis):
            # Act
            result = cli_runner.invoke(project, ["list"])

        # Assert
        assert result.exit_code == 1
        assert "Error: Failed to list projects (Status: 500) - Internal Server Error" in result.output

    def test_list_projects_help_message(self, cli_runner: CliRunner) -> None:
        """Test the help message for list_projects command."""
        # Act
        result = cli_runner.invoke(project, ["list", "--help"])

        # Assert
        assert result.exit_code == 0
        assert "list" in result.output
        assert "--id" in result.output
        assert "--skip" in result.output
        assert "--limit" in result.output
        assert "--archived" in result.output
        assert "--json" in result.output


@pytest.mark.unit
@pytest.mark.cli
class TestUpdateProjectCommand:
    """Test cases for the update_project command."""

    def test_update_project_success(
        self, cli_runner: CliRunner, mock_sync_apis: Mock, sample_project: api_models.Project, mock_config: Path
    ) -> None:
        """Test successful project update."""
        # Arrange
        mock_sync_apis.projects_api.read_project_api_v1_projects__id__get.return_value = sample_project
        mock_sync_apis.projects_api.update_project_api_v1_projects__id__put.return_value = sample_project

        with patch("th_cli.commands.project.SyncApis", return_value=mock_sync_apis):
            # Act
            result = cli_runner.invoke(project, ["update", "--id", "1", "--config", str(mock_config)])

        # Assert
        assert result.exit_code == 0
        assert "Project 'Test Project' was updated." in result.output
        mock_sync_apis.projects_api.update_project_api_v1_projects__id__put.assert_called_once()

    def test_update_project_config_file_not_found(
        self,
        cli_runner: CliRunner,
        mock_sync_apis: Mock,
    ) -> None:
        """Test project update with non-existent config file."""
        # Arrange
        with patch("th_cli.commands.project.SyncApis", return_value=mock_sync_apis):
            # Act
            result = cli_runner.invoke(project, ["update", "--id", "1", "--config", "nonexistent.json"])

        # Assert
        assert result.exit_code == 1
        assert "File not found: nonexistent.json" in result.output

    def test_update_project_invalid_json_config(
        self, cli_runner: CliRunner, mock_sync_apis: Mock, temp_dir: Path
    ) -> None:
        """Test project update with invalid JSON in config file."""
        # Arrange
        invalid_config_file = temp_dir / "invalid.json"
        invalid_config_file.write_text("{ invalid json content")

        with patch("th_cli.commands.project.SyncApis", return_value=mock_sync_apis):
            # Act
            result = cli_runner.invoke(project, ["update", "--id", "1", "--config", str(invalid_config_file)])

        # Assert
        assert result.exit_code == 1
        assert "Error: Failed to parse JSON parameter" in result.output

    def test_update_project_api_error(
        self, cli_runner: CliRunner, mock_sync_apis: Mock, mock_config: Path, sample_project: api_models.Project
    ) -> None:
        """Test project update with API error."""
        # Arrange
        api_exception = UnexpectedResponse(
            status_code=404,
            content=b"Not Found",
        )
        mock_sync_apis.projects_api.read_project_api_v1_projects__id__get.return_value = sample_project
        mock_sync_apis.projects_api.update_project_api_v1_projects__id__put.side_effect = api_exception

        with patch("th_cli.commands.project.SyncApis", return_value=mock_sync_apis):
            # Act
            result = cli_runner.invoke(project, ["update", "--id", "1", "--config", str(mock_config)])

        # Assert
        assert result.exit_code == 1
        assert "Error: Failed to update project with '1' (Status: 404) - Not Found" in result.output

    def test_update_project_help_message(self, cli_runner: CliRunner) -> None:
        """Test the help message for update_project command."""
        # Act
        result = cli_runner.invoke(project, ["update", "--help"])

        # Assert
        assert result.exit_code == 0
        assert "update" in result.output
        assert "--id" in result.output
        assert "--config" in result.output


@pytest.mark.unit
@pytest.mark.cli
class TestEditProjectCommand:
    """Test cases for the edit_project command."""

    def test_edit_project_success(
        self, cli_runner: CliRunner, mock_sync_apis: Mock, sample_project: api_models.Project
    ) -> None:
        """Test successful project edit with a single field changed."""
        # Arrange
        edited_config = json.loads(json.dumps(sample_project.config))
        edited_config["dut_config"]["setup_code"] = "99999999"

        mock_sync_apis.projects_api.read_project_api_v1_projects__id__get.return_value = sample_project
        mock_sync_apis.projects_api.update_project_api_v1_projects__id__put.return_value = sample_project

        with patch("th_cli.commands.project.SyncApis", return_value=mock_sync_apis):
            with patch("th_cli.commands.project.click.edit", return_value=json.dumps(edited_config, indent=2)):
                # Act
                result = cli_runner.invoke(project, ["edit", "--id", "1"])

        # Assert
        assert result.exit_code == 0
        assert "Project 'Test Project' was updated." in result.output
        mock_sync_apis.projects_api.update_project_api_v1_projects__id__put.assert_called_once()
        _, kwargs = mock_sync_apis.projects_api.update_project_api_v1_projects__id__put.call_args
        assert kwargs["body"].config["dut_config"]["setup_code"] == "99999999"

    def test_edit_project_no_changes_made_aborts(
        self, cli_runner: CliRunner, mock_sync_apis: Mock, sample_project: api_models.Project
    ) -> None:
        """Test that returning None from click.edit (no save) aborts cleanly."""
        # Arrange
        mock_sync_apis.projects_api.read_project_api_v1_projects__id__get.return_value = sample_project

        with patch("th_cli.commands.project.SyncApis", return_value=mock_sync_apis):
            with patch("th_cli.commands.project.click.edit", return_value=None):
                # Act
                result = cli_runner.invoke(project, ["edit", "--id", "1"])

        # Assert
        assert result.exit_code == 0
        assert "No changes made" in result.output
        mock_sync_apis.projects_api.update_project_api_v1_projects__id__put.assert_not_called()

    def test_edit_project_identical_content_aborts(
        self, cli_runner: CliRunner, mock_sync_apis: Mock, sample_project: api_models.Project
    ) -> None:
        """Test that saving unchanged content aborts without calling the API."""
        # Arrange
        mock_sync_apis.projects_api.read_project_api_v1_projects__id__get.return_value = sample_project
        unchanged_text = json.dumps(sample_project.config, indent=2)

        with patch("th_cli.commands.project.SyncApis", return_value=mock_sync_apis):
            with patch("th_cli.commands.project.click.edit", return_value=unchanged_text):
                # Act
                result = cli_runner.invoke(project, ["edit", "--id", "1"])

        # Assert
        assert result.exit_code == 0
        assert "No changes detected" in result.output
        mock_sync_apis.projects_api.update_project_api_v1_projects__id__put.assert_not_called()

    def test_edit_project_invalid_json_retries_then_succeeds(
        self, cli_runner: CliRunner, mock_sync_apis: Mock, sample_project: api_models.Project
    ) -> None:
        """Test that invalid JSON reopens the editor and a subsequent valid save succeeds."""
        # Arrange
        edited_config = json.loads(json.dumps(sample_project.config))
        edited_config["dut_config"]["setup_code"] = "99999999"

        mock_sync_apis.projects_api.read_project_api_v1_projects__id__get.return_value = sample_project
        mock_sync_apis.projects_api.update_project_api_v1_projects__id__put.return_value = sample_project

        with patch("th_cli.commands.project.SyncApis", return_value=mock_sync_apis):
            with patch(
                "th_cli.commands.project.click.edit",
                side_effect=["{ invalid json", json.dumps(edited_config, indent=2)],
            ) as mock_edit:
                # Act
                result = cli_runner.invoke(project, ["edit", "--id", "1"])

        # Assert
        assert result.exit_code == 0
        assert "Invalid JSON" in result.output
        assert mock_edit.call_count == 2
        mock_sync_apis.projects_api.update_project_api_v1_projects__id__put.assert_called_once()

    def test_edit_project_invalid_json_exceeds_retries_aborts(
        self, cli_runner: CliRunner, mock_sync_apis: Mock, sample_project: api_models.Project
    ) -> None:
        """Test that persistently invalid JSON exhausts retries and aborts."""
        # Arrange
        mock_sync_apis.projects_api.read_project_api_v1_projects__id__get.return_value = sample_project

        with patch("th_cli.commands.project.SyncApis", return_value=mock_sync_apis):
            with patch("th_cli.commands.project.click.edit", return_value="{ still invalid") as mock_edit:
                # Act
                result = cli_runner.invoke(project, ["edit", "--id", "1"])

        # Assert
        assert result.exit_code == 1
        assert "Exceeded maximum retry attempts" in result.output
        assert mock_edit.call_count == 3
        mock_sync_apis.projects_api.update_project_api_v1_projects__id__put.assert_not_called()

    def test_edit_project_new_key_prompts_confirm_accept(
        self, cli_runner: CliRunner, mock_sync_apis: Mock, sample_project: api_models.Project
    ) -> None:
        """Test that a new top-level key triggers a confirmation prompt, and accepting proceeds."""
        # Arrange
        edited_config = json.loads(json.dumps(sample_project.config))
        edited_config["new_field"] = "value"

        mock_sync_apis.projects_api.read_project_api_v1_projects__id__get.return_value = sample_project
        mock_sync_apis.projects_api.update_project_api_v1_projects__id__put.return_value = sample_project

        with patch("th_cli.commands.project.SyncApis", return_value=mock_sync_apis):
            with patch("th_cli.commands.project.click.edit", return_value=json.dumps(edited_config, indent=2)):
                with patch("th_cli.commands.project.click.confirm", return_value=True) as mock_confirm:
                    # Act
                    result = cli_runner.invoke(project, ["edit", "--id", "1"])

        # Assert
        assert result.exit_code == 0
        assert "new_field" in result.output
        mock_confirm.assert_called_once()
        mock_sync_apis.projects_api.update_project_api_v1_projects__id__put.assert_called_once()

    def test_edit_project_new_key_prompts_confirm_decline_retries(
        self, cli_runner: CliRunner, mock_sync_apis: Mock, sample_project: api_models.Project
    ) -> None:
        """Test that declining the new-key confirmation reopens the editor for another attempt."""
        # Arrange
        config_with_new_key = json.loads(json.dumps(sample_project.config))
        config_with_new_key["new_field"] = "value"

        fixed_config = json.loads(json.dumps(sample_project.config))
        fixed_config["dut_config"]["setup_code"] = "99999999"

        mock_sync_apis.projects_api.read_project_api_v1_projects__id__get.return_value = sample_project
        mock_sync_apis.projects_api.update_project_api_v1_projects__id__put.return_value = sample_project

        with patch("th_cli.commands.project.SyncApis", return_value=mock_sync_apis):
            with patch(
                "th_cli.commands.project.click.edit",
                side_effect=[
                    json.dumps(config_with_new_key, indent=2),
                    json.dumps(fixed_config, indent=2),
                ],
            ) as mock_edit:
                with patch("th_cli.commands.project.click.confirm", return_value=False):
                    # Act
                    result = cli_runner.invoke(project, ["edit", "--id", "1"])

        # Assert
        assert result.exit_code == 0
        assert mock_edit.call_count == 2
        mock_sync_apis.projects_api.update_project_api_v1_projects__id__put.assert_called_once()

    def test_edit_project_nested_new_key_detected(
        self, cli_runner: CliRunner, mock_sync_apis: Mock, sample_project: api_models.Project
    ) -> None:
        """Test that a new key nested below the top level is detected via the dotted-path diff."""
        # Arrange
        edited_config = json.loads(json.dumps(sample_project.config))
        edited_config["network"]["wifi"]["new_nested_key"] = "value"

        mock_sync_apis.projects_api.read_project_api_v1_projects__id__get.return_value = sample_project
        mock_sync_apis.projects_api.update_project_api_v1_projects__id__put.return_value = sample_project

        with patch("th_cli.commands.project.SyncApis", return_value=mock_sync_apis):
            with patch("th_cli.commands.project.click.edit", return_value=json.dumps(edited_config, indent=2)):
                with patch("th_cli.commands.project.click.confirm", return_value=True):
                    # Act
                    result = cli_runner.invoke(project, ["edit", "--id", "1"])

        # Assert
        assert result.exit_code == 0
        assert "network.wifi.new_nested_key" in result.output

    def test_edit_project_backend_422_string_detail_retries(
        self, cli_runner: CliRunner, mock_sync_apis: Mock, sample_project: api_models.Project
    ) -> None:
        """Test that a string-shaped 422 detail is surfaced and the editor reopens to retry."""
        # Arrange
        edited_config = json.loads(json.dumps(sample_project.config))
        edited_config["dut_config"]["setup_code"] = "99999999"

        api_exception = UnexpectedResponse(status_code=422, content={"detail": "some validation error message"})

        mock_sync_apis.projects_api.read_project_api_v1_projects__id__get.return_value = sample_project
        mock_sync_apis.projects_api.update_project_api_v1_projects__id__put.side_effect = [
            api_exception,
            sample_project,
        ]

        with patch("th_cli.commands.project.SyncApis", return_value=mock_sync_apis):
            with patch(
                "th_cli.commands.project.click.edit",
                return_value=json.dumps(edited_config, indent=2),
            ) as mock_edit:
                # Act
                result = cli_runner.invoke(project, ["edit", "--id", "1"])

        # Assert
        assert result.exit_code == 0
        assert "some validation error message" in result.output
        assert mock_edit.call_count == 2
        assert mock_sync_apis.projects_api.update_project_api_v1_projects__id__put.call_count == 2

    def test_edit_project_backend_422_list_detail_formats_locs(
        self, cli_runner: CliRunner, mock_sync_apis: Mock, sample_project: api_models.Project
    ) -> None:
        """Test that a list-shaped 422 detail (FastAPI request validation) is formatted readably."""
        # Arrange
        edited_config = json.loads(json.dumps(sample_project.config))
        edited_config["dut_config"]["setup_code"] = "99999999"

        api_exception = UnexpectedResponse(
            status_code=422,
            content={
                "detail": [
                    {
                        "loc": ["body", "config", "th_config", "prompt_timeout_seconds"],
                        "msg": "value is not a valid integer",
                        "type": "type_error.integer",
                    }
                ]
            },
        )

        mock_sync_apis.projects_api.read_project_api_v1_projects__id__get.return_value = sample_project
        mock_sync_apis.projects_api.update_project_api_v1_projects__id__put.side_effect = [
            api_exception,
            sample_project,
        ]

        with patch("th_cli.commands.project.SyncApis", return_value=mock_sync_apis):
            with patch(
                "th_cli.commands.project.click.edit",
                return_value=json.dumps(edited_config, indent=2),
            ):
                # Act
                result = cli_runner.invoke(project, ["edit", "--id", "1"])

        # Assert
        assert result.exit_code == 0
        assert "config.th_config.prompt_timeout_seconds: value is not a valid integer" in result.output

    def test_edit_project_backend_422_exceeds_retries_aborts(
        self, cli_runner: CliRunner, mock_sync_apis: Mock, sample_project: api_models.Project
    ) -> None:
        """Test that a persistent 422 exhausts retries and aborts without saving."""
        # Arrange
        edited_config = json.loads(json.dumps(sample_project.config))
        edited_config["dut_config"]["setup_code"] = "99999999"

        api_exception = UnexpectedResponse(status_code=422, content={"detail": "always invalid"})

        mock_sync_apis.projects_api.read_project_api_v1_projects__id__get.return_value = sample_project
        mock_sync_apis.projects_api.update_project_api_v1_projects__id__put.side_effect = api_exception

        with patch("th_cli.commands.project.SyncApis", return_value=mock_sync_apis):
            with patch(
                "th_cli.commands.project.click.edit",
                return_value=json.dumps(edited_config, indent=2),
            ) as mock_edit:
                # Act
                result = cli_runner.invoke(project, ["edit", "--id", "1"])

        # Assert
        assert result.exit_code == 1
        assert "Exceeded maximum retry attempts" in result.output
        assert mock_edit.call_count == 3
        assert mock_sync_apis.projects_api.update_project_api_v1_projects__id__put.call_count == 3

    def test_edit_project_backend_404_does_not_retry(
        self, cli_runner: CliRunner, mock_sync_apis: Mock, sample_project: api_models.Project
    ) -> None:
        """Test that a non-422 error (e.g. 404) fails immediately without retrying."""
        # Arrange
        edited_config = json.loads(json.dumps(sample_project.config))
        edited_config["dut_config"]["setup_code"] = "99999999"

        api_exception = UnexpectedResponse(status_code=404, content=b"Not Found")

        mock_sync_apis.projects_api.read_project_api_v1_projects__id__get.return_value = sample_project
        mock_sync_apis.projects_api.update_project_api_v1_projects__id__put.side_effect = api_exception

        with patch("th_cli.commands.project.SyncApis", return_value=mock_sync_apis):
            with patch(
                "th_cli.commands.project.click.edit",
                return_value=json.dumps(edited_config, indent=2),
            ) as mock_edit:
                # Act
                result = cli_runner.invoke(project, ["edit", "--id", "1"])

        # Assert
        assert result.exit_code == 1
        assert "Error: Failed to update project with '1' (Status: 404) - Not Found" in result.output
        assert mock_edit.call_count == 1

    def test_edit_project_read_project_api_error(self, cli_runner: CliRunner, mock_sync_apis: Mock) -> None:
        """Test that a failure fetching the project aborts before opening the editor."""
        # Arrange
        api_exception = UnexpectedResponse(status_code=404, content=b"Not Found")
        mock_sync_apis.projects_api.read_project_api_v1_projects__id__get.side_effect = api_exception

        with patch("th_cli.commands.project.SyncApis", return_value=mock_sync_apis):
            with patch("th_cli.commands.project.click.edit") as mock_edit:
                # Act
                result = cli_runner.invoke(project, ["edit", "--id", "1"])

        # Assert
        assert result.exit_code == 1
        assert "Error: Failed to fetch project with ID '1'" in result.output
        mock_edit.assert_not_called()

    def test_edit_project_help_message(self, cli_runner: CliRunner) -> None:
        """Test the help message for the edit_project command."""
        # Act
        result = cli_runner.invoke(project, ["edit", "--help"])

        # Assert
        assert result.exit_code == 0
        assert "edit" in result.output
        assert "--id" in result.output

    def test_edit_project_missing_required_id(self, cli_runner: CliRunner, mock_sync_apis: Mock) -> None:
        """Test that omitting the required --id option fails without making API calls."""
        with patch("th_cli.commands.project.SyncApis", return_value=mock_sync_apis):
            # Act
            result = cli_runner.invoke(project, ["edit"])

        # Assert
        assert result.exit_code != 0
        mock_sync_apis.projects_api.read_project_api_v1_projects__id__get.assert_not_called()


@pytest.mark.unit
@pytest.mark.cli
class TestExportProjectCommand:
    """Test cases for the project export command."""

    def test_export_project_success_default_filename(
        self,
        cli_runner: CliRunner,
        mock_sync_apis: Mock,
        sample_project: api_models.Project,
        temp_dir: Path,
    ) -> None:
        """Test successful project export with auto-generated filename."""
        # Arrange
        project_create = api_models.ProjectCreate(
            name="Test Project",
            config=sample_project.config,
            pics=api_models.PICS(clusters={}),
        )
        mock_sync_apis.projects_api.export_project_config_api_v1_projects__id__export_get.return_value = (
            project_create
        )

        with patch("th_cli.commands.project.SyncApis", return_value=mock_sync_apis):
            with cli_runner.isolated_filesystem(temp_dir=temp_dir):
                # Act
                result = cli_runner.invoke(project, ["export", "--id", "1"])

        # Assert
        assert result.exit_code == 0
        assert "exported to" in result.output
        mock_sync_apis.projects_api.export_project_config_api_v1_projects__id__export_get.assert_called_once_with(id=1)

    def test_export_project_success_custom_filename(
        self,
        cli_runner: CliRunner,
        mock_sync_apis: Mock,
        sample_project: api_models.Project,
        temp_dir: Path,
    ) -> None:
        """Test successful project export to a specified output file."""
        # Arrange
        project_create = api_models.ProjectCreate(
            name="Test Project",
            config=sample_project.config,
            pics=api_models.PICS(clusters={}),
        )
        mock_sync_apis.projects_api.export_project_config_api_v1_projects__id__export_get.return_value = (
            project_create
        )
        output_path = str(temp_dir / "my_export.json")

        with patch("th_cli.commands.project.SyncApis", return_value=mock_sync_apis):
            # Act
            result = cli_runner.invoke(project, ["export", "--id", "1", "--output-file", output_path])

        # Assert
        assert result.exit_code == 0
        assert f"exported to '{output_path}'" in result.output
        assert Path(output_path).exists()
        saved = json.loads(Path(output_path).read_text())
        assert saved["name"] == "Test Project"

    def test_export_project_file_content_is_valid_json(
        self,
        cli_runner: CliRunner,
        mock_sync_apis: Mock,
        sample_project: api_models.Project,
        temp_dir: Path,
    ) -> None:
        """Test that the exported file contains valid JSON matching the project config."""
        # Arrange
        project_create = api_models.ProjectCreate(
            name="My Device",
            config=sample_project.config,
            pics=api_models.PICS(clusters={}),
        )
        mock_sync_apis.projects_api.export_project_config_api_v1_projects__id__export_get.return_value = (
            project_create
        )
        output_path = str(temp_dir / "export.json")

        with patch("th_cli.commands.project.SyncApis", return_value=mock_sync_apis):
            result = cli_runner.invoke(project, ["export", "--id", "42", "--output-file", output_path])

        assert result.exit_code == 0
        data = json.loads(Path(output_path).read_text())
        assert data["name"] == "My Device"
        assert "config" in data

    def test_export_project_api_error(
        self,
        cli_runner: CliRunner,
        mock_sync_apis: Mock,
    ) -> None:
        """Test project export with API error."""
        # Arrange
        mock_sync_apis.projects_api.export_project_config_api_v1_projects__id__export_get.side_effect = (
            UnexpectedResponse(status_code=404, content=b"Not Found")
        )

        with patch("th_cli.commands.project.SyncApis", return_value=mock_sync_apis):
            result = cli_runner.invoke(project, ["export", "--id", "99"])

        assert result.exit_code == 1
        assert "Error: Failed to export project ID '99' (Status: 404) - Not Found" in result.output

    def test_export_project_help_message(self, cli_runner: CliRunner) -> None:
        """Test the help message for the export command."""
        result = cli_runner.invoke(project, ["export", "--help"])

        assert result.exit_code == 0
        assert "--id" in result.output
        assert "--output-file" in result.output


@pytest.mark.unit
@pytest.mark.cli
class TestImportProjectCommand:
    """Test cases for the project import command."""

    def test_import_project_success(
        self,
        cli_runner: CliRunner,
        mock_sync_apis: Mock,
        sample_project: api_models.Project,
        temp_dir: Path,
    ) -> None:
        """Test successful project import from a JSON file."""
        # Arrange
        import_file = temp_dir / "import.json"
        import_file.write_text(
            json.dumps({"name": "Imported Project", "config": sample_project.config, "pics": {"clusters": {}}})
        )
        mock_sync_apis.projects_api.importproject_config_api_v1_projects_import_post.return_value = sample_project

        with patch("th_cli.commands.project.SyncApis", return_value=mock_sync_apis):
            result = cli_runner.invoke(project, ["import", "--file", str(import_file)])

        # Assert
        assert result.exit_code == 0
        assert f"Project '{sample_project.name}' imported with ID {sample_project.id}" in result.output
        mock_sync_apis.projects_api.importproject_config_api_v1_projects_import_post.assert_called_once()

    def test_import_project_file_not_found(
        self,
        cli_runner: CliRunner,
        mock_sync_apis: Mock,
    ) -> None:
        """Test project import with a non-existent file (Click validates exists=True)."""
        with patch("th_cli.commands.project.SyncApis", return_value=mock_sync_apis):
            result = cli_runner.invoke(project, ["import", "--file", "nonexistent.json"])

        assert result.exit_code == 2
        assert "does not exist" in result.output

    def test_import_project_api_error(
        self,
        cli_runner: CliRunner,
        mock_sync_apis: Mock,
        sample_project: api_models.Project,
        temp_dir: Path,
    ) -> None:
        """Test project import with API error."""
        # Arrange
        import_file = temp_dir / "import.json"
        import_file.write_text(
            json.dumps({"name": "Imported Project", "config": sample_project.config, "pics": {"clusters": {}}})
        )
        mock_sync_apis.projects_api.importproject_config_api_v1_projects_import_post.side_effect = (
            UnexpectedResponse(status_code=422, content=b"Unprocessable Entity")
        )

        with patch("th_cli.commands.project.SyncApis", return_value=mock_sync_apis):
            result = cli_runner.invoke(project, ["import", "--file", str(import_file)])

        assert result.exit_code == 1
        assert "422" in result.output

    def test_import_project_passes_file_bytes_to_api(
        self,
        cli_runner: CliRunner,
        mock_sync_apis: Mock,
        sample_project: api_models.Project,
        temp_dir: Path,
    ) -> None:
        """Test that the import command sends the file bytes to the API correctly."""
        # Arrange
        payload = {"name": "Byte Check Project", "config": sample_project.config, "pics": {"clusters": {}}}
        import_file = temp_dir / "import.json"
        import_file.write_text(json.dumps(payload))
        mock_sync_apis.projects_api.importproject_config_api_v1_projects_import_post.return_value = sample_project

        with patch("th_cli.commands.project.SyncApis", return_value=mock_sync_apis):
            cli_runner.invoke(project, ["import", "--file", str(import_file)])

        call_args = mock_sync_apis.projects_api.importproject_config_api_v1_projects_import_post.call_args
        body = call_args.kwargs["body"]
        assert body.import_file == import_file.read_bytes()

    def test_import_project_help_message(self, cli_runner: CliRunner) -> None:
        """Test the help message for the import command."""
        result = cli_runner.invoke(project, ["import", "--help"])

        assert result.exit_code == 0
        assert "--file" in result.output


@pytest.mark.unit
@pytest.mark.cli
class TestProjectLogsTimeout:
    """`project logs` must not use httpx's 5s default: the backend sends the first byte only after it has built the
    whole archive, so the wait grows with the project."""

    def invoke_logs(self, cli_runner, mock_sync_apis, mock_api_client, temp_dir, **download):
        mock_sync_apis.projects_api.download_project_logs_api_v1_projects__id__logs_get.configure_mock(**download)
        with patch("th_cli.commands.project.get_client", return_value=mock_api_client) as get_client:
            with patch("th_cli.commands.project.SyncApis", return_value=mock_sync_apis):
                with cli_runner.isolated_filesystem(temp_dir=temp_dir):
                    result = cli_runner.invoke(project, ["logs", "--id", "1"])
                    written = list(Path(".").iterdir())
        return result, get_client, written

    def test_logs_asks_for_an_extended_timeout(
        self, cli_runner, mock_sync_apis, mock_api_client, sample_project, temp_dir
    ):
        mock_sync_apis.projects_api.read_project_api_v1_projects__id__get.return_value = sample_project
        result, get_client, _ = self.invoke_logs(
            cli_runner, mock_sync_apis, mock_api_client, temp_dir, return_value=b"zip"
        )
        assert result.exit_code == 0
        assert get_client.call_args.kwargs["timeout"] is PROJECT_LOGS_TIMEOUT
        assert PROJECT_LOGS_TIMEOUT.read >= 120.0  # at least what a single execution's log download gets
        assert PROJECT_LOGS_TIMEOUT.connect == 10.0

    def test_other_project_commands_keep_the_default_timeout(self, cli_runner, mock_sync_apis, mock_api_client):
        mock_sync_apis.projects_api.read_projects_api_v1_projects__get.return_value = []
        with patch("th_cli.commands.project.get_client", return_value=mock_api_client) as get_client:
            with patch("th_cli.commands.project.SyncApis", return_value=mock_sync_apis):
                cli_runner.invoke(project, ["list"])
        assert get_client.call_args.kwargs["timeout"] is None

    def test_a_read_timeout_is_reported_as_slow_not_as_backend_down(
        self, cli_runner, mock_sync_apis, mock_api_client, temp_dir
    ):
        error = ResponseHandlingException(httpx.ReadTimeout(""))
        result, _, written = self.invoke_logs(cli_runner, mock_sync_apis, mock_api_client, temp_dir, side_effect=error)
        assert result.exit_code == 1
        assert "no data received for 300s" in result.output
        assert "accepted the connection" in result.output
        assert "Is the backend running?" not in result.output  # the connection worked
        assert written == []  # no partial file

    def test_a_refused_connection_still_gets_the_backend_hint(
        self, cli_runner, mock_sync_apis, mock_api_client, temp_dir
    ):
        error = ResponseHandlingException(httpx.ConnectError(""))
        result, _, _ = self.invoke_logs(cli_runner, mock_sync_apis, mock_api_client, temp_dir, side_effect=error)
        assert result.exit_code == 1
        assert "ConnectError" in result.output
        assert "Is the backend running?" in result.output
        assert "no data received" not in result.output

    def test_only_a_read_timeout_is_reported_as_slow_archive(
        self, cli_runner, mock_sync_apis, mock_api_client, temp_dir
    ):
        """Connect, write and pool timeouts do not say the backend accepted the connection and is busy."""
        for exc in (httpx.ConnectTimeout(""), httpx.WriteTimeout(""), httpx.PoolTimeout("")):
            error = ResponseHandlingException(exc)
            result, _, _ = self.invoke_logs(cli_runner, mock_sync_apis, mock_api_client, temp_dir, side_effect=error)
            assert result.exit_code == 1, type(exc).__name__
            assert "no data received" not in result.output, type(exc).__name__
            assert "accepted the connection" not in result.output, type(exc).__name__


@pytest.mark.unit
@pytest.mark.cli
class TestProjectLogsCommand:
    """Test cases for the project logs command."""

    def test_logs_flat_success_default_filename(
        self,
        cli_runner: CliRunner,
        mock_sync_apis: Mock,
        sample_project: api_models.Project,
        temp_dir: Path,
    ) -> None:
        """Test successful flat log download with auto-generated filename."""
        mock_sync_apis.projects_api.download_project_logs_api_v1_projects__id__logs_get.return_value = b"log content"
        mock_sync_apis.projects_api.read_project_api_v1_projects__id__get.return_value = sample_project

        with patch("th_cli.commands.project.SyncApis", return_value=mock_sync_apis):
            with cli_runner.isolated_filesystem(temp_dir=temp_dir):
                result = cli_runner.invoke(project, ["logs", "--id", "1"])

        assert result.exit_code == 0
        assert "saved to" in result.output
        assert "flat" in result.output
        mock_sync_apis.projects_api.download_project_logs_api_v1_projects__id__logs_get.assert_called_once_with(
            id=1, grouped=False
        )

    def test_logs_grouped_success_default_filename(
        self,
        cli_runner: CliRunner,
        mock_sync_apis: Mock,
        sample_project: api_models.Project,
        temp_dir: Path,
    ) -> None:
        """Test successful grouped log download with auto-generated filename."""
        mock_sync_apis.projects_api.download_project_logs_api_v1_projects__id__logs_get.return_value = b"zip content"
        mock_sync_apis.projects_api.read_project_api_v1_projects__id__get.return_value = sample_project

        with patch("th_cli.commands.project.SyncApis", return_value=mock_sync_apis):
            with cli_runner.isolated_filesystem(temp_dir=temp_dir):
                result = cli_runner.invoke(project, ["logs", "--id", "1", "--grouped"])

        assert result.exit_code == 0
        assert "grouped" in result.output
        mock_sync_apis.projects_api.download_project_logs_api_v1_projects__id__logs_get.assert_called_once_with(
            id=1, grouped=True
        )

    def test_logs_custom_output_file(
        self,
        cli_runner: CliRunner,
        mock_sync_apis: Mock,
        sample_project: api_models.Project,
        temp_dir: Path,
    ) -> None:
        """Test log download to a specified output file."""
        mock_sync_apis.projects_api.download_project_logs_api_v1_projects__id__logs_get.return_value = b"zip content"
        output_path = str(temp_dir / "my_logs.zip")

        with patch("th_cli.commands.project.SyncApis", return_value=mock_sync_apis):
            result = cli_runner.invoke(project, ["logs", "--id", "1", "--output-file", output_path])

        assert result.exit_code == 0
        assert f"saved to '{output_path}'" in result.output
        assert Path(output_path).read_bytes() == b"zip content"

    def test_logs_file_content_is_written(
        self,
        cli_runner: CliRunner,
        mock_sync_apis: Mock,
        sample_project: api_models.Project,
        temp_dir: Path,
    ) -> None:
        """Test that the downloaded bytes are written correctly to disk."""
        expected_bytes = b"PK\x03\x04fakezipdata"
        mock_sync_apis.projects_api.download_project_logs_api_v1_projects__id__logs_get.return_value = expected_bytes
        output_path = str(temp_dir / "output.zip")

        with patch("th_cli.commands.project.SyncApis", return_value=mock_sync_apis):
            cli_runner.invoke(project, ["logs", "--id", "42", "--output-file", output_path])

        assert Path(output_path).read_bytes() == expected_bytes

    def test_logs_api_error_project_not_found(
        self,
        cli_runner: CliRunner,
        mock_sync_apis: Mock,
    ) -> None:
        """A 404 for a missing project gives a friendly, non-JSON message."""
        mock_sync_apis.projects_api.download_project_logs_api_v1_projects__id__logs_get.side_effect = (
            UnexpectedResponse(status_code=404, content={"detail": "Project not found"})
        )

        with patch("th_cli.commands.project.SyncApis", return_value=mock_sync_apis):
            result = cli_runner.invoke(project, ["logs", "--id", "99"])

        assert result.exit_code == 1
        assert "Project ID '99' not found." in result.output

    def test_logs_api_error_non_404_uses_generic_handler(
        self,
        cli_runner: CliRunner,
        mock_sync_apis: Mock,
    ) -> None:
        """Non-404 API errors still go through the generic error handler."""
        mock_sync_apis.projects_api.download_project_logs_api_v1_projects__id__logs_get.side_effect = (
            UnexpectedResponse(status_code=500, content=b"Internal Server Error")
        )

        with patch("th_cli.commands.project.SyncApis", return_value=mock_sync_apis):
            result = cli_runner.invoke(project, ["logs", "--id", "99"])

        assert result.exit_code == 1
        assert "500" in result.output

    def test_logs_no_executions_returns_error_and_writes_no_file(
        self,
        cli_runner: CliRunner,
        mock_sync_apis: Mock,
        temp_dir: Path,
    ) -> None:
        """A project with no test run executions surfaces a friendly message
        instead of writing an empty/unusable zip file to disk. Mirrors the
        dict-shaped content the real API client delivers via response.json()."""
        mock_sync_apis.projects_api.download_project_logs_api_v1_projects__id__logs_get.side_effect = (
            UnexpectedResponse(
                status_code=404,
                content={"detail": "Project 11 has no test run executions to download logs for"},
            )
        )

        with patch("th_cli.commands.project.SyncApis", return_value=mock_sync_apis):
            with cli_runner.isolated_filesystem(temp_dir=temp_dir):
                result = cli_runner.invoke(project, ["logs", "--id", "11"])

                assert result.exit_code == 1
                assert "Nothing to download" in result.output
                assert list(Path(".").glob("*.zip")) == []

    def test_logs_no_executions_with_string_content_fallback(
        self,
        cli_runner: CliRunner,
        mock_sync_apis: Mock,
        temp_dir: Path,
    ) -> None:
        """Also handles JSON-string content, in case the client ever
        surfaces the raw response body instead of a parsed dict."""
        mock_sync_apis.projects_api.download_project_logs_api_v1_projects__id__logs_get.side_effect = (
            UnexpectedResponse(
                status_code=404,
                content='{"detail": "Project 11 has no test run executions to download logs for"}',
            )
        )

        with patch("th_cli.commands.project.SyncApis", return_value=mock_sync_apis):
            with cli_runner.isolated_filesystem(temp_dir=temp_dir):
                result = cli_runner.invoke(project, ["logs", "--id", "11"])

                assert result.exit_code == 1
                assert "Nothing to download" in result.output
                assert list(Path(".").glob("*.zip")) == []

    def test_logs_prints_progress_notice_before_download(
        self,
        cli_runner: CliRunner,
        mock_sync_apis: Mock,
        sample_project: api_models.Project,
        temp_dir: Path,
    ) -> None:
        """A heads-up is printed before the request, since building the zip
        server-side can take a while for large projects."""
        mock_sync_apis.projects_api.download_project_logs_api_v1_projects__id__logs_get.return_value = b"log content"
        mock_sync_apis.projects_api.read_project_api_v1_projects__id__get.return_value = sample_project

        with patch("th_cli.commands.project.SyncApis", return_value=mock_sync_apis):
            with cli_runner.isolated_filesystem(temp_dir=temp_dir):
                result = cli_runner.invoke(project, ["logs", "--id", "1"])

        assert result.exit_code == 0
        assert "Downloading logs for project 1" in result.output
        assert "may take a while" in result.output

    def test_logs_falls_back_to_default_filename_when_project_name_lookup_fails(
        self,
        cli_runner: CliRunner,
        mock_sync_apis: Mock,
        temp_dir: Path,
    ) -> None:
        """Logs are still written even if fetching the project name fails."""
        mock_sync_apis.projects_api.download_project_logs_api_v1_projects__id__logs_get.return_value = b"zip content"
        mock_sync_apis.projects_api.read_project_api_v1_projects__id__get.side_effect = RuntimeError(
            "network glitch"
        )

        with patch("th_cli.commands.project.SyncApis", return_value=mock_sync_apis):
            with cli_runner.isolated_filesystem(temp_dir=temp_dir):
                result = cli_runner.invoke(project, ["logs", "--id", "7"])

                assert result.exit_code == 0
                assert "saved to 'project-7-logs.zip'" in result.output
                assert Path("project-7-logs.zip").read_bytes() == b"zip content"

    def test_logs_help_message(self, cli_runner: CliRunner) -> None:
        """Test the help message for the logs command."""
        result = cli_runner.invoke(project, ["logs", "--help"])

        assert result.exit_code == 0
        assert "--id" in result.output
        assert "--grouped" in result.output
        assert "--output-file" in result.output


@pytest.mark.unit
@pytest.mark.cli
class TestApplicableTestsCommand:
    """Test cases for the project applicable-tests command."""

    @staticmethod
    def _mock_response(mock_sync_apis: Mock, test_cases: list[str]) -> Mock:
        api = mock_sync_apis.projects_api.applicable_test_cases_api_v1_projects__id__applicable_test_cases_get
        api.return_value = api_models.PICSApplicableTestCases(test_cases=test_cases)
        return api

    def test_applicable_tests_lists_sorted_ids(self, cli_runner: CliRunner, mock_sync_apis: Mock) -> None:
        """Test IDs are printed one per line, sorted."""
        api = self._mock_response(mock_sync_apis, ["TC-OO-2.1", "TC-ACL-2.1"])

        with patch("th_cli.commands.project.SyncApis", return_value=mock_sync_apis):
            result = cli_runner.invoke(project, ["applicable-tests", "--id", "3"])

        assert result.exit_code == 0
        assert result.stdout.splitlines() == ["TC-ACL-2.1", "TC-OO-2.1"]
        assert "Applicable test case(s) for project 3:" in result.stderr
        api.assert_called_once_with(id=3)

    def test_applicable_tests_empty(self, cli_runner: CliRunner, mock_sync_apis: Mock) -> None:
        """An empty result prints no IDs and still prints the header."""
        self._mock_response(mock_sync_apis, [])

        with patch("th_cli.commands.project.SyncApis", return_value=mock_sync_apis):
            result = cli_runner.invoke(project, ["applicable-tests", "--id", "3"])

        assert result.exit_code == 0
        assert result.stdout == ""
        assert "Applicable test case(s) for project 3:" in result.stderr

    def test_applicable_tests_json(self, cli_runner: CliRunner, mock_sync_apis: Mock) -> None:
        """--json prints the raw response."""
        self._mock_response(mock_sync_apis, ["TC-ACL-2.1"])

        with patch("th_cli.commands.project.SyncApis", return_value=mock_sync_apis):
            result = cli_runner.invoke(project, ["applicable-tests", "--id", "3", "--json"])

        assert result.exit_code == 0
        assert json.loads(result.stdout) == {"test_cases": ["TC-ACL-2.1"]}

    def test_applicable_tests_api_error(self, cli_runner: CliRunner, mock_sync_apis: Mock) -> None:
        """A backend error is reported with the project ID."""
        mock_sync_apis.projects_api.applicable_test_cases_api_v1_projects__id__applicable_test_cases_get.side_effect = (
            UnexpectedResponse(status_code=404, content=b"Not Found")
        )

        with patch("th_cli.commands.project.SyncApis", return_value=mock_sync_apis):
            result = cli_runner.invoke(project, ["applicable-tests", "--id", "99"])

        assert result.exit_code == 1
        assert "Failed to get applicable test cases for project ID '99' (Status: 404)" in result.output

    def test_applicable_tests_requires_id(self, cli_runner: CliRunner) -> None:
        result = cli_runner.invoke(project, ["applicable-tests"])

        assert result.exit_code != 0

    def test_applicable_tests_help_message(self, cli_runner: CliRunner) -> None:
        result = cli_runner.invoke(project, ["applicable-tests", "--help"])

        assert result.exit_code == 0
        assert "--id" in result.output
        assert "--json" in result.output
