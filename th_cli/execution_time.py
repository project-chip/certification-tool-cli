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
"""Elapsed-time summary for a finished test run execution.

Durations come from the started_at / completed_at timestamps the backend records
for the run, its suites and its test cases, so the CLI needs no timers of its own.
"""

from datetime import datetime, timedelta
from typing import Any

from th_cli.api_lib_autogen import models as m

_MIN_LABEL_WIDTH = 40
_GAP = 2


def compute_duration(started_at: datetime | None, completed_at: datetime | None) -> timedelta | None:
    """Return completed_at - started_at, or None if either is missing or inconsistent.

    A test case that never started (or never finished, e.g. the run was aborted
    mid-case) has no meaningful duration, so it yields None rather than a guess.
    """
    if started_at is None or completed_at is None:
        return None
    try:
        duration = completed_at - started_at
    except TypeError:  # naive vs. timezone-aware datetimes
        return None
    return duration if duration >= timedelta(0) else None


def format_duration(duration: timedelta | None) -> str:
    """Format a duration as HH:MM:SS (hours may exceed 2 digits); '' when unknown."""
    if duration is None:
        return ""
    total_seconds = round(duration.total_seconds())
    hours, remainder = divmod(total_seconds, 3600)
    minutes, seconds = divmod(remainder, 60)
    return f"{hours:02d}:{minutes:02d}:{seconds:02d}"


def _seconds(duration: timedelta | None) -> int | None:
    return None if duration is None else round(duration.total_seconds())


def build_execution_time_summary(run: m.TestRunExecutionWithChildren) -> dict[str, Any]:
    """Build a JSON-serializable timing summary for a run, its suites and test cases."""
    suites: list[dict[str, Any]] = []
    for suite in sorted(run.test_suite_executions or [], key=lambda s: s.execution_index):
        cases: list[dict[str, Any]] = []
        case_durations: list[timedelta] = []
        for case in sorted(suite.test_case_executions or [], key=lambda c: c.execution_index):
            case_duration = compute_duration(case.started_at, case.completed_at)
            if case_duration is not None:
                case_durations.append(case_duration)
            cases.append(
                {
                    "id": case.public_id,
                    "state": case.state.value,
                    "started_at": case.started_at.isoformat() if case.started_at else None,
                    "completed_at": case.completed_at.isoformat() if case.completed_at else None,
                    "duration_seconds": _seconds(case_duration),
                }
            )

        suite_duration = compute_duration(suite.started_at, suite.completed_at)
        if suite_duration is None:
            # Fall back to the sum of the cases that did run. Sum the exact durations and
            # round once, so many sub-second cases don't each round down to zero.
            suite_duration = sum(case_durations, timedelta(0)) if case_durations else None
        suite_seconds = _seconds(suite_duration)

        suites.append(
            {
                "id": suite.public_id,
                "state": suite.state.value,
                "duration_seconds": suite_seconds,
                "test_cases": cases,
            }
        )

    return {
        "run_id": run.id,
        "title": run.title,
        "state": run.state.value,
        "started_at": run.started_at.isoformat() if run.started_at else None,
        "completed_at": run.completed_at.isoformat() if run.completed_at else None,
        "total_seconds": _seconds(compute_duration(run.started_at, run.completed_at)),
        "test_suites": suites,
    }


def _format_seconds(seconds: int | None) -> str:
    return format_duration(None if seconds is None else timedelta(seconds=seconds))


def format_execution_time_summary(summary: dict[str, Any]) -> str:
    """Render the summary built by build_execution_time_summary as text.

    The label column grows with the longest suite/test id so times never run into the name.
    """
    suite_labels = [f"Suite: {suite['id']}" for suite in summary["test_suites"]]
    case_labels = [f"  {case['id']}" for suite in summary["test_suites"] for case in suite["test_cases"]]
    width = max([_MIN_LABEL_WIDTH, len("Total elapsed"), *(len(label) + _GAP for label in suite_labels + case_labels)])

    title = "Execution time summary"
    lines = [title, "-" * len(title)]
    for suite, suite_label in zip(summary["test_suites"], suite_labels):
        lines.append(f"{suite_label:<{width}}{_format_seconds(suite['duration_seconds'])}".rstrip())
        for case in suite["test_cases"]:
            duration = _format_seconds(case["duration_seconds"])
            lines.append(f"{'  ' + case['id']:<{width}}{duration:<10}{case['state'].upper()}".rstrip())
    lines.append("-" * len(title))
    lines.append(f"{'Total elapsed':<{width}}{_format_seconds(summary['total_seconds'])}".rstrip())
    return "\n".join(lines)
