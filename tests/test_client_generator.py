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
"""The API client generator must not undo what is committed in api_lib_autogen/."""

import ast
import importlib.util
from pathlib import Path

import pytest

ROOT = Path(__file__).parent.parent
GENERATOR = ROOT / "scripts" / "datamodel_generate_client.py"
COMMITTED_EXCEPTIONS = ROOT / "th_cli" / "api_lib_autogen" / "exceptions.py"


def _generated_exceptions(tmp_path: Path) -> str:
    spec = importlib.util.spec_from_file_location("datamodel_generate_client", GENERATOR)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)

    generator = module.APIGenerator.__new__(module.APIGenerator)  # no OpenAPI spec is needed for this file
    generator.output_dir = tmp_path
    generator._generate_exceptions()
    return (tmp_path / "exceptions.py").read_text()


@pytest.mark.unit
class TestClientGenerator:
    def test_generated_exceptions_match_the_committed_file(self, tmp_path: Path) -> None:
        """exceptions.py is written from a template in the generator, so a change made only to the
        committed file (such as describe_error) is lost the next time the client is generated and
        breaks the CLI at import. Compared as code, since black formats the generated file afterwards."""
        generated = ast.dump(ast.parse(_generated_exceptions(tmp_path)))
        committed = ast.dump(ast.parse(COMMITTED_EXCEPTIONS.read_text()))

        assert generated == committed, (
            "scripts/datamodel_generate_client.py (_generate_exceptions) and "
            "th_cli/api_lib_autogen/exceptions.py differ: change the template, then regenerate"
        )

    def test_generated_exceptions_define_describe_error(self, tmp_path: Path) -> None:
        assert "def describe_error(" in _generated_exceptions(tmp_path)
