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
from typing import Any

import pytest

ROOT = Path(__file__).parent.parent
GENERATOR = ROOT / "scripts" / "datamodel_generate_client.py"
AUTOGEN = ROOT / "th_cli" / "api_lib_autogen"
COMMITTED_EXCEPTIONS = AUTOGEN / "exceptions.py"
COMMITTED_API_CLIENT = AUTOGEN / "api_client.py"


def _generator(tmp_path: Path) -> Any:
    spec = importlib.util.spec_from_file_location("datamodel_generate_client", GENERATOR)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)

    generator = module.APIGenerator.__new__(module.APIGenerator)  # no OpenAPI spec is needed for these files
    generator.output_dir = tmp_path
    generator.import_name = "th_cli.api_lib_autogen"
    generator.parser = module.OpenAPIParser({})  # an empty spec: no API classes, only the fixed part
    return generator


def _generated_exceptions(tmp_path: Path) -> str:
    _generator(tmp_path)._generate_exceptions()
    return (tmp_path / "exceptions.py").read_text()


def _generated_api_client(tmp_path: Path) -> str:
    _generator(tmp_path)._generate_api_client()
    return (tmp_path / "api_client.py").read_text()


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

    def test_generated_api_client_class_matches_the_committed_file(self, tmp_path: Path) -> None:
        """Same for the ApiClient class of api_client.py, which is also written from a template (the rest
        of the file has one class per API tag, which needs the real spec). Compared as code, so the
        formatting that black applies afterwards does not matter."""

        def api_client_class(source: str) -> str:
            classes = [node for node in ast.parse(source).body if isinstance(node, ast.ClassDef)]
            return ast.dump(next(node for node in classes if node.name == "ApiClient"))

        assert api_client_class(_generated_api_client(tmp_path)) == api_client_class(
            COMMITTED_API_CLIENT.read_text()
        ), (
            "scripts/datamodel_generate_client.py (_generate_api_client) and "
            "th_cli/api_lib_autogen/api_client.py differ: change the template, then regenerate"
        )
