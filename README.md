<!--
 *
 * Copyright (c) 2026 Project CHIP Authors
 *
 * Licensed under the Apache License, Version 2.0 (the "License");
 * you may not use this file except in compliance with the License.
 * You may obtain a copy of the License at
 *
 * http://www.apache.org/licenses/LICENSE-2.0
 *
 * Unless required by applicable law or agreed to in writing, software
 * distributed under the License is distributed on an "AS IS" BASIS,
 * WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
 * See the License for the specific language governing permissions and
 * limitations under the License.
-->

# Instructions

Please refer to the main repository for how to use these tools [here](https://github.com/project-chip/certification-tool)


# CSA Certification Tool - CLI

CLI tool for using the CSA Test Harness

## Requirements

1. Ubuntu Server OS
2. Python >= 3.12
3. Poetry installed (see: https://python-poetry.org/docs/#installation)

## Setup

1. Open terminal in the root folder and run the command `./scripts/th_cli_install.sh`
2. Change the url in config.json if required:

```json
    "hostname" : "192.168.x.x" //Change this to your Raspberry Pi IP address/localhost for local development
```

3. Run `th-cli --help` to check available commands

## Commands

```
Commands:
  abort-testing               Abort the current test execution
  available-tests             Get a list of available tests
  doctor                      Diagnose problems reaching the backend
  project                     Manage the application projects
  rescan-tests                Rescan available test collections
  runner-options              List the global options of the SDK test runner
  run-tests                   Create a new test run from selected tests
  test-run-execution          List test run executions and read logs
  test-runner-status          Get the current Matter test runner status
```

### available-tests

Run `th-cli available-tests` to get a list of tests available in Test Harness, printed in YAML. For JSON respond, use `th-cli available-tests --json` .

Options:
- `--json`: Print the JSON response for more details.
- `--compact`: Show test IDs only, 4 per line.
- `--cluster <name>`: Filter by cluster name (e.g. `--cluster ACE`, `CADMIN`, `CC`).
- `--group-by-cluster`: Group test cases by cluster, 4 per line.
- `--tests-list <ids>`, `-t <ids>`: Only these test cases, as a comma-separated list, in the same format as
  `run-tests` (e.g. `-t TC-ACE-1.1,TC_ACE_1_3`; case, `-`, `_` and `.` are interchangeable). On its own it shows
  the details of those tests; combine it with `--parameters` to see their parameters. IDs that match nothing, and
  selected tests that accept no parameters, are reported together before the summary line. The command fails when
  no ID matches. Results that fit on the screen are printed directly; longer ones go through the pager.
- `--parameters`: Show the parameters of the test cases that accept any, with their type and default value, and the
  collection and suite of each test. Combine with `--cluster` to narrow the list
  (e.g. `th-cli available-tests --parameters --cluster ACE`). `--json` and the default YAML output also include a
  `parameters` list for every test case.
- `--show-example`: With `--parameters` (it turns it on if it is missing), also show an example of the
  `test_parameters` to put in the project config to set the parameters listed, with their defaults as values. YAML
  parameters are keys of their own; Python parameters go through the typed arguments such as `"int-arg": "NAME:5"`.
  Without it, no example is shown. Use it with `-t` to keep the example short, as `test_parameters` is one
  dictionary for the whole run.

For YAML tests, the names are keys to set in `test_parameters`. For Python tests they are the parameters the test
script reads (e.g. `PIXIT.CANBEMADEBUSY`), found by scanning the script, so the list is best effort. They are passed
through the typed SDK arguments of `test_parameters` according to their type, e.g.
`"bool-arg": "PIXIT.CANBEMADEBUSY:true"` (see `th-cli runner-options` for the argument names).

Examples:

```bash
# All test cases that accept parameters, or only one cluster
th-cli available-tests --parameters
th-cli available-tests --parameters --cluster ACE

# Specific test cases, YAML and Python tests together (the ID format is the same as in run-tests)
th-cli available-tests --parameters -t TC-ACE-1.1,TC_COMPRO_2_3

# Also show an example of the project config that sets those parameters
th-cli available-tests --parameters --show-example -t TC-ACE-1.1,TC_COMPRO_2_3
```

Example output (shortened):

```text
Test Case Parameters

TC-ACE-1.1
  Collection: SDK YAML Tests
  Suite:      FirstChipToolSuite
  Parameters:
    endpoint  int  default: 0

TC_COMPRO_2_3
  Collection: SDK Python Tests
  Suite:      Python Testing Suite - Auto commissioning
  Parameters:
    ed_discriminator  int     default: 3841
    ed_passcode       int     default: 20202021
    ed_transport      string  default: "wifipaf"
    ed_app_path       -       default: -

Test cases with parameters: 2 of 2

Project config example (test_parameters, with the defaults as values):
{
  "test_parameters": {
    "endpoint": 0,
    "int-arg": "ed_discriminator:3841 ed_passcode:20202021",
    "string-arg": "ed_transport:wifipaf"
  }
}
test_parameters is one dictionary for the whole run, so tests that share a name share the value.
```

Notes:
- A parameter with no default, or whose type has no typed argument (such as `json`), is left out of the example and
  named on a "Not included, set them yourself" line. Set it with the typed argument that matches its type. A Python
  string that is empty or has spaces is left out too, as the backend splits the value of a typed argument on spaces.
- `test_parameters` has one value per name for the whole run. When the selected tests declare different defaults for
  the same parameter, the first one is used and a "Conflicting defaults" line names the tests and values.
- `--json` cannot be combined with `--parameters`, `--show-example` or `--tests-list`, and `--tests-list` needs at
  least one ID. With a backend that does not send the parameters, the command fails instead of reporting that the
  tests take none.
- Python tests that declare their parameters with the SDK's `@pixit` decorator are listed from the declaration. It
  adds a description under the parameter, and a `required` marker when the test fails without it. A required
  parameter with no default is named on a separate "Required ... set them yourself" line of the example.
- `nodeId` and `cluster` of YAML tests are not listed, as the test runner ignores them as test parameters. For Python
  tests, parameters starting with `ci_only_` (switches of the SDK's own CI) are not listed.
- For Python tests the list is best effort, as the SDK does not declare the parameters of a test. Runner options that
  are not read as test parameters, such as `--endpoint`, are not listed per test; use `th-cli runner-options` for
  the options of the test runner. The test script and its header comments remain the reference.
- Test cases are sorted by their numbers (`TC-ACE-1.2` before `TC-ACE-1.10`). The title is shown after the ID only
  when it is not the same name.
- The output is colored on a terminal. Set `TH_CLI_NO_COLOR=1` to disable the colors; piped output is always plain.

### test-runner-status

Run `th-cli test-runner-status` to get the current state of the Matter test runner. For JSON respond, add `--json`.

### doctor

Run `th-cli doctor` when the CLI cannot talk to the backend. It checks, and reports as pass / warn / fail / skip:

- **config**: which `config.json` is used (or that the example file or defaults were used) and the backend host. A
  broken `config.json` is reported here instead of aborting the command.
- **backend reachable**: `GET /api/v1/version` with a 5 s timeout, reported as connection refused, DNS failure,
  timeout or the HTTP status.
- **versions**: the CLI version and SHA next to the backend version, SHA, SDK tag and database revision.
- **test runner** and **database**: the runner state and a database-backed call (`/projects/`). A failure here is a
  warning.
- **Docker containers** (backend, frontend, db, proxy): skipped when `docker` is not installed.

The command exits with a non-zero status if a check fails.

Options:
- `--json`: Print the results as JSON.
- `--no-docker`: Skip the Docker container checks.
- `--log-lines <N>`: Include the last N lines of the backend container log.
- `--no-redact`: Do not mask IP and MAC addresses.

The output is meant to be pasted into issues. Values of keys such as passwords, network keys, datasets, tokens and
setup codes, and credentials in URLs, are always masked. IP and MAC addresses are masked unless `--no-redact` is given.

### abort-testing

Run `th-cli abort-testing` to abort the test run execution that is currently running.

### rescan-tests

Run `th-cli rescan-tests` to make the Test Harness pick up newly added or edited side-loaded test scripts without
restarting the backend. The backend re-discovers all test collections and the command reports what changed, grouped by
test collection:

```
Rescanned test collections successfully (6 found)

Custom SDK Python Tests
  + TC-FAKE-1.1-custom           added
  ~ TC-ACE-1.3-custom            modified
  - TC-OLD-1.1-custom            removed
No changes in: SDK Python Tests, SDK YAML Tests
```

When nothing changed, the command says `No changes detected.`. Scripts that could not be parsed are skipped and listed
with the reason, and the Python files added, modified or removed in the *custom* folder are listed under `Custom files`.

The rescan cannot run while a test is executing: the command fails with `Test Engine is busy.`, so wait for the run to
finish or abort it with `th-cli abort-testing`. See the Side Loading section of the Matter TH User Guide for details.

### runner-options

Run `th-cli runner-options` to list the global options of the SDK test runner, one per line with the `--`
prefix, as they are passed after `--` in `run-tests` and as `test_parameters` in a project or execution configuration:

```
--int-arg
--timeout
...
```

The options are read from the runner inside the SDK container when the backend starts and on `th-cli rescan-tests`, and
cached by the backend. If the cache is unavailable, a warning is printed, no options are listed and the backend does
not validate the test parameters of Python tests when a test run is created. Run `th-cli rescan-tests` to refresh it.

These are the options that `test_parameters` is validated against, so a typo can be caught before a run is created. They are
the same for every test: the parameters of an individual test are not part of this list. Test parameters declared in the
`config` section of YAML tests are accepted as well, but are not listed either.

### run-tests

Run `th-cli run-tests --tests-list <tests> --project-id <ID> [--title, -n <title>] [--config, -c <config>] [--pics-config-folder, -p <pics-config-folder>] [--tc-params-file, -m <mapping-file>] [--no-color] [--no-streaming] [--prompt-timeout <seconds>] [--no-time-summary] [--timing-json <file>] [-- <extra-sdk-args>]` to start a new test execution.

Required:
- `--tests-list`: Comma-separated list of test case identifiers (e.g. --tests-list TC-ACE-1.1,TC_ACE_1_3)
- `--project-id`: ID of the project that this test run belongs to (use `th-cli project list` to find it). The run fails if the project does not exist.

> **Breaking change:** `--project-id` is now mandatory. Earlier versions fell back to a default project named
> "CLI Project Execution" when it was omitted; that default no longer exists. Scripts that call `run-tests` without
> `--project-id` must be updated.

Optional:
- `--title`: Custom title for the test run. If not provided, the current timestamp will be used as the default.
- `--config`: Path to the JSON config file. **Accepts two formats:**
  - **Config-only**: `{"network": {...}, "dut_config": {...}}`
  - **Full project format**: `{"name": "...", "config": {...}}` (automatically extracts config)
  
  This allows the same JSON file to work with `project create`, `project update`, and `run-tests` commands. If not provided, the project's default configuration will be used.
- `--pics-config-folder`: Path to the folder that contains PICS files. If not specified, no PICS file will be used.
- `--tc-params-file`, `-m`: Path to a JSON file that maps TC IDs to their `test_parameters` (e.g. `int-arg`, `string-arg`, `timeout`). TC IDs are matched case-insensitively with the separators `-`, `_` and `.` normalised, and TC IDs not found in the file are silently skipped. Precedence, lowest to highest: project config, `--tc-params-file`, `--config` file, `--` inline args. See the *TC Parameters Mapping File* section of the Matter TH User Guide.
- `--no-color`: Disable all colors from the CLI's output text of this test run execution
- `--no-streaming`: Disable the real-time log streaming via web browser (enabled by default).
- `--prompt-timeout`: Override the user-prompt response timeout, in seconds, for this run only (`th_config.prompt_timeout_seconds`).
- `--time-summary` / `--no-time-summary`: Print (default) or hide the execution time summary shown when the run finishes. It lists the elapsed time (`H:MM:SS`, e.g. `0:01:35`) of each test case, each test suite and the whole run, and is also printed when the run fails or is aborted. Test cases that never started show no time.
- `--timing-json`: Write the same timing data (per test case, suite and total, in seconds) to a JSON file, for scripts and CI. The file is still written when `--no-time-summary` is used.
- `-- <extra-sdk-args>`: Pass additional arguments directly to the SDK container Python tests. Use the double dash (`--`) separator followed by any SDK test arguments. These arguments will be added to every Python test execution in the run.

**Example config files:**

Config-only format:
```json
{
  "network": {
    "wifi": {"ssid": "MyNetwork", "password": "MyPassword"}
  },
  "dut_config": {
    "pairing_mode": "ble-wifi",
    "setup_code": "20202021"
  }
}
```

Full project format (works with all commands):
```json
{
  "name": "My Project",
  "config": {
    "network": {
      "wifi": {"ssid": "MyNetwork", "password": "MyPassword"}
    },
    "dut_config": {
      "pairing_mode": "ble-wifi",
      "setup_code": "20202021"
    }
  }
}
```

**Passing Extra Arguments to SDK Tests:**

You can pass additional arguments directly to the SDK container test execution using the `--` separator. Everything after `--` will be passed as-is to the Python test runner.

Examples:
```bash
# Enable trace logging for all tests in the run
th-cli run-tests -t TC-ACE-1.1 --project-id 1 -- --trace-to json:log

# Pass boolean argument
th-cli run-tests -t TC-ACE-1.1,TC-ACE-1.2 --project-id 1 -- --bool-arg flag:true

# Pass multiple extra arguments
th-cli run-tests -t TC-ACE-1.1 --project-id 1 -- --timeout 60 --int-arg some-arg:1 --bool-arg flag:true

# Combine with other CLI options
th-cli run-tests -t TC-ACE-1.1 --project-id 1 --config my-config.json --no-color -- --trace-to json:log
```

Common SDK test arguments you might want to use for example:
- `--endpoint <value>` - Choose the device endpoint
- `--trace-to json:log` - Enable detailed trace logging
- `--timeout <seconds>` - Override default test timeout
- `--int-arg <name>:<value>` - Pass integer argument to test
- `--bool-arg <name>:<true|false>` - Pass boolean argument to test
- `--string-arg <name>:<value>` - Pass string argument to test
- `--hex-arg <name>:<hex-value>` - Pass hex value argument to test

**Note:** These extra arguments are applied to ALL Test Cases in the test run. Invalid arguments could cause test failures, so ensure the arguments are valid for the SDK test framework.

### Test Run Execution

Run `th-cli test-run-execution` (or `th-cli test-run-execution list`) to fetch the history of test runs. Use `--skip` and `--limit` for pagination, `--sort asc|desc` to order by ID (default `desc`), `--project-id` to filter by project, `--archived` to list only archived test runs, and `--all` to fetch every test run with screen pagination (cannot be combined with `--limit`).

Run `th-cli test-run-execution --id {id}` with a test run execution id to fetch the information for that test run.

For JSON respond, add `--json` to the command.

The following subcommands are available: `list`, `log`, `pics-export`, `delete`, `rename`, `archive`, `unarchive`, `repeat`, `export` and `import`.

### Test Run Execution Log

Run `th-cli test-run-execution log --id {id}` to download the log of a test run execution. Use `--output-file` to override the default filename (the test run execution title) and `--grouped` to download a zip archive of the logs grouped by test case state.

The `--log` flag of `th-cli test-run-execution` is deprecated; use this command instead.

### Test Run Execution PICS Export

Run `th-cli test-run-execution pics-export --id {id}` to export the PICS actually used by a test run execution to a zip file. Use `--output-file` to override the default filename (the test run execution title).

### Test Run Execution Delete

Run `th-cli test-run-execution delete --id {id}` to delete a test run execution. It asks for confirmation unless `--yes` is given.

### Test Run Execution Rename

Run `th-cli test-run-execution rename --id {id} --name {new name}` to rename a test run execution. Both parameters are required.

### Test Run Execution Archive and Unarchive

Run `th-cli test-run-execution archive --id {id}` to archive a test run execution, and `th-cli test-run-execution unarchive --id {id}` to restore it. Archived test runs are only listed with `th-cli test-run-execution list --archived`.

### Test Run Execution Repeat

Run `th-cli test-run-execution repeat --id {id}` to create a new test run execution with
the same selected tests and config as an existing one, then start it and attach to it the
same way `run-tests` does (and the frontend's "Repeat" action does): streaming live test
progress and forwarding any user prompts to this terminal. Use `--title` to override the
generated title (defaults to the original title with an updated timestamp; the backend
always appends a timestamp regardless). As with `run-tests`, `--no-color` disables colored
output and `--no-streaming` disables the real-time web log viewer (enabled by default) for
the new execution.

### Test Run Execution Export

Run `th-cli test-run-execution export --id {id}` to export a test run execution's config
and results to a JSON file. Use `--output-file` to override the default filename
(`<execution-title>-execution.json`).

### Test Run Execution Import

Run `th-cli test-run-execution import --file {file} --project-id {id}` to import a test
run execution previously written by `test-run-execution export` into the given project.
The backend rejects the import if the file's `db_revision` doesn't match the destination
instance's current database revision.

### Project Create

Run `th-cli project create --name {project name} --config {config file}` to create a new project. Project name is required. Use `--pics-config-folder` to load the PICS XML files of a directory into the project.

### Project List

Run `th-cli project list` to fetch projects. Use `--skip` and `--limit` for pagination. Use `--archived` to fetch archived projects only.

Run `th-cli project list --id {id}` with a project id to fetch the information for that specific project.

For JSON respond, add `--json` to the command.

### Project Delete

Run `th-cli project delete --id {id}` to delete a project.

### Project Udpdate

Run `th-cli project update --id {id} --config {config file}` to update a project. Both parameters are required. Config must be a full test environment config file.

### Project Applicable Tests

Run `th-cli project applicable-tests --id {id}` to list the test cases that apply to a project, based on its PICS configuration and `dmp_test_skip` setting. Test IDs are printed one per line (sorted) on stdout and a header line goes to stderr, so the output can be piped, e.g. `th-cli project applicable-tests --id 5 | grep TC-ACL`. For the raw JSON response, add `--json`.

This differs from `th-cli available-tests`, which lists every test case known to the Test Harness regardless of project: a test that requires a PICS item disabled in the project appears in `available-tests` but not in `project applicable-tests`.

### Project Edit

Run `th-cli project edit --id {id}` to interactively edit a project's config in your
local editor ($VISUAL/$EDITOR). Only the `config` portion is editable. On save, the
CLI checks for new/unknown keys not present in the original config (the backend does
not reject all unknown fields) and asks for confirmation before persisting. If the
JSON is invalid or the server rejects the change, the editor reopens with your last
edit preserved so nothing is lost.

The editor used is picked from the `$VISUAL` environment variable first, then `$EDITOR`,
falling back to `vim`/`nano`/`vi` if neither is set. To use a different editor, set one
of these before running the command, e.g. `EDITOR=nano th-cli project edit --id {id}`.

### Project Export

Run `th-cli project export --id {id}` to export a project's config to a JSON file. Use `--output-file` to override the default filename (`<project-name>-project-config.json`).

### Project Import

Run `th-cli project import --file {file}` to create a project from a JSON file previously written by `project export`.

### Project Logs

Run `th-cli project logs --id {id}` to download all logs of a project as a single zip archive. Use `--grouped` to download the logs organized by test case state instead of flat log files, and `--output-file` to override the default filename (`<project-name>-logs.zip`).

## Command Colors
By default, the CLI application presents colored texts for all the available commands, specially for the log of test run executions from the `th-cli run-tests` command.
If the users need to disable the colors from the tool's output, they may use one of the options presented below:

1. Use the option flag `--no-color` from the `run-tests` command to remove color for that execution (e.g `th-cli run-tests --no-color -t TC-ACE-1.1 --project-id 1`)
2. Prepend the environment variable `TH_CLI_NO_COLOR` set to True to the `run-test` command (e.g `TH_CLI_NO_COLOR=1 th-cli run-tests -t TC-ACE-1.1 --project-id 1`)
3. Export the environment variable and use the CLI normally on the same terminal instance (e.g Use `export TH_CLI_NO_COLOR=1` before using the CLI commands)

For the item `3` above, it's possible to change permanently adding the `TH_CLI_NO_COLOR=1` variable to the shell profile (e.g. `~/.bashrc`).
After that, resetting that terminal or any new one will present no color for all the CLI commands.

## Development

The source files are organized in `./th_cli/`.

### Add new command

The project uses [click](https://click.palletsprojects.com/) to declare commands.
To add a new `command` to the CLI:

-   Add a new file in `./th_cli/commands`
-   Import the new command in `./th_cli/commands/__init__.py`
-   Import and add the new command to the `root` group in `./th_cli/main.py`

### VS Code Environment

This project comes with a pre-configured dev-container for VS Code. This takes care of all dependencies and configuring
type-checker, linters and auto-formatting.

### Test Harness API Client

A major component of the CLI is the calling the Test Harness API. We're auto-generating a python client for this API
using [fastapi_client](https://github.com/dmontagu/fastapi_client) based on the `openapi.json` published by the
Test Harness backend.

To update our client:

-   update `openapi.json` in the root of this project
-   run `./scripts/generate_client` (This requires Docker to be installed)

### New Dependencies

The project dependencies are managed with [Poetry](https://python-poetry.org).
To add a new dependency, run `poetry add <package-name>`.

#### Checking Dependencies

The project dependencies may be scanned to look for known vulnerabilities or conflicts for all the poetry packages
configured. For that, run the following command after the tool installation to verify the current status of the
required dependencies:

-  `poetry run python ./scripts/check_deps.py`

### Linting and formatting

The GitHub Project will run linting with Black, Flake8 and mypy on PRs. But these are also available
in convenient scripts:

-   `./scripts/lint.sh`
-   `./scripts/format.sh`

The VS Code dev-container is also configured to do this automatically on file save.
