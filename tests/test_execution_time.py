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
"""Tests for the execution time summary."""

import json
from datetime import datetime, timedelta, timezone
from unittest.mock import AsyncMock, Mock

import pytest

from th_cli.api_lib_autogen import models as m
from th_cli.commands.run_tests import _report_execution_time
from th_cli.execution_time import (
    build_execution_time_summary,
    compute_duration,
    format_duration,
    format_execution_time_summary,
)

T0 = datetime(2026, 1, 1, 10, 0, 0, tzinfo=timezone.utc)


def _at(seconds: int) -> datetime:
    return T0 + timedelta(seconds=seconds)


def _case(public_id, index, state, start=None, end=None):
    return m.TestCaseExecution.model_construct(
        public_id=public_id,
        execution_index=index,
        state=state,
        started_at=None if start is None else _at(start),
        completed_at=None if end is None else _at(end),
    )


def _suite(public_id, index, cases, start=None, end=None, state=m.TestStateEnum.passed):
    return m.TestSuiteExecution.model_construct(
        public_id=public_id,
        execution_index=index,
        state=state,
        started_at=None if start is None else _at(start),
        completed_at=None if end is None else _at(end),
        test_case_executions=cases,
    )


def _run(suites, start=0, end=320, state=m.TestStateEnum.failed):
    return m.TestRunExecutionWithChildren.model_construct(
        id=7,
        title="run",
        state=state,
        started_at=None if start is None else _at(start),
        completed_at=None if end is None else _at(end),
        test_suite_executions=suites,
    )


class TestDuration:
    def test_compute_duration(self) -> None:
        assert compute_duration(_at(0), _at(95)) == timedelta(seconds=95)

    @pytest.mark.parametrize("start,end", [(None, _at(1)), (_at(1), None), (None, None), (_at(10), _at(5))])
    def test_compute_duration_unknown(self, start, end) -> None:
        assert compute_duration(start, end) is None

    def test_compute_duration_mixed_naive_and_aware(self) -> None:
        assert compute_duration(datetime(2026, 1, 1), _at(5)) is None

    @pytest.mark.parametrize(
        "seconds,expected",
        [(0, "00:00:00"), (95, "00:01:35"), (252, "00:04:12"), (3661, "01:01:01"), (360000, "100:00:00")],
    )
    def test_format_duration(self, seconds, expected) -> None:
        assert format_duration(timedelta(seconds=seconds)) == expected

    def test_format_duration_rounds_to_nearest_second(self) -> None:
        assert format_duration(timedelta(seconds=1.6)) == "00:00:02"

    def test_format_duration_none_is_blank(self) -> None:
        assert format_duration(None) == ""


class TestSummary:
    def test_per_case_suite_and_total(self) -> None:
        run = _run(
            [
                _suite(
                    "FirstSuite",
                    0,
                    [
                        _case("TC-ACL-2.1", 0, m.TestStateEnum.passed, 0, 95),
                        _case("TC-ACL-2.2", 1, m.TestStateEnum.failed, 95, 252),
                    ],
                    start=0,
                    end=252,
                )
            ],
            end=320,
        )
        summary = build_execution_time_summary(run)
        assert summary["total_seconds"] == 320
        suite = summary["test_suites"][0]
        assert suite["duration_seconds"] == 252
        assert [c["duration_seconds"] for c in suite["test_cases"]] == [95, 157]

    def test_suite_without_timestamps_sums_its_cases(self) -> None:
        cases = [_case("A", 0, m.TestStateEnum.passed, 0, 10), _case("B", 1, m.TestStateEnum.passed, 10, 25)]
        run = _run([_suite("S", 0, cases)])
        assert build_execution_time_summary(run)["test_suites"][0]["duration_seconds"] == 25

    def test_suite_fallback_sums_exact_durations_before_rounding(self) -> None:
        cases = [
            m.TestCaseExecution.model_construct(
                public_id=f"C{i}",
                execution_index=i,
                state=m.TestStateEnum.passed,
                started_at=_at(0),
                completed_at=_at(0) + timedelta(seconds=0.49),
            )
            for i in range(10)
        ]
        run = _run([_suite("S", 0, cases)])
        assert build_execution_time_summary(run)["test_suites"][0]["duration_seconds"] == 5

    def test_aborted_run_shows_no_time_for_cases_that_never_started(self) -> None:
        run = _run(
            [
                _suite(
                    "S",
                    0,
                    [
                        _case("A", 0, m.TestStateEnum.passed, 0, 30),
                        _case("B", 1, m.TestStateEnum.cancelled),
                    ],
                    start=0,
                    end=30,
                    state=m.TestStateEnum.cancelled,
                )
            ],
            end=None,
            state=m.TestStateEnum.cancelled,
        )
        summary = build_execution_time_summary(run)
        assert summary["total_seconds"] is None
        assert summary["test_suites"][0]["test_cases"][1]["duration_seconds"] is None
        text = format_execution_time_summary(summary)
        assert "Total elapsed" in text
        case_line = next(line for line in text.splitlines() if line.strip().startswith("B"))
        assert case_line.split() == ["B", "CANCELLED"]

    def test_ordering_follows_execution_index(self) -> None:
        run = _run([_suite("S2", 1, []), _suite("S1", 0, [])])
        assert [s["id"] for s in build_execution_time_summary(run)["test_suites"]] == ["S1", "S2"]

    def test_text_format(self) -> None:
        run = _run(
            [_suite("FirstChipToolSuite", 0, [_case("TC-ACL-2.1", 0, m.TestStateEnum.passed, 0, 95)], start=0, end=252)]
        )
        lines = format_execution_time_summary(build_execution_time_summary(run)).splitlines()
        assert lines[0] == "Execution time summary"
        assert lines[2] == "Suite: FirstChipToolSuite".ljust(40) + "00:04:12"
        assert lines[3] == "  TC-ACL-2.1".ljust(40) + "00:01:35".ljust(10) + "PASSED"
        assert lines[-1] == "Total elapsed".ljust(40) + "00:05:20"

    def test_long_suite_name_keeps_a_gap_before_the_time(self) -> None:
        name = "Python Testing Suite - Auto commissioning"
        run = _run([_suite(name, 0, [_case("TC_ACE_1_3", 0, m.TestStateEnum.passed, 0, 11)], start=0, end=37)])
        suite_line = format_execution_time_summary(build_execution_time_summary(run)).splitlines()[2]
        assert suite_line.startswith(f"Suite: {name}  ")
        assert suite_line.endswith("00:00:37")


class TestReportExecutionTime:
    @pytest.mark.asyncio
    async def test_prints_and_writes_json(self, tmp_path, capsys) -> None:
        run = _run([_suite("S", 0, [_case("A", 0, m.TestStateEnum.passed, 0, 5)], start=0, end=5)])
        apis = Mock()
        apis.test_run_executions_api.read_test_run_execution_api_v1_test_run_executions__id__get = AsyncMock(
            return_value=run
        )
        out = tmp_path / "timing.json"
        await _report_execution_time(apis, 7, str(out))
        assert "Execution time summary" in capsys.readouterr().out
        assert json.loads(out.read_text())["total_seconds"] == 320

    @pytest.mark.asyncio
    async def test_api_failure_only_warns(self, capsys) -> None:
        apis = Mock()
        apis.test_run_executions_api.read_test_run_execution_api_v1_test_run_executions__id__get = AsyncMock(
            side_effect=RuntimeError("boom")
        )
        await _report_execution_time(apis, 7)
        assert "Could not print execution time summary" in capsys.readouterr().err

    @pytest.mark.asyncio
    async def test_hidden_summary_prints_nothing_but_still_writes_json(self, tmp_path, capsys) -> None:
        run = _run([_suite("S", 0, [_case("A", 0, m.TestStateEnum.passed, 0, 5)], start=0, end=5)])
        apis = Mock()
        apis.test_run_executions_api.read_test_run_execution_api_v1_test_run_executions__id__get = AsyncMock(
            return_value=run
        )
        out = tmp_path / "timing.json"
        await _report_execution_time(apis, 7, str(out), show_summary=False)
        assert "Execution time summary" not in capsys.readouterr().out
        assert json.loads(out.read_text())["run_id"] == 7

    @pytest.mark.asyncio
    async def test_nothing_requested_skips_the_api_call(self) -> None:
        apis = Mock()
        read_run = AsyncMock()
        apis.test_run_executions_api.read_test_run_execution_api_v1_test_run_executions__id__get = read_run
        await _report_execution_time(apis, 7, None, show_summary=False)
        read_run.assert_not_called()
