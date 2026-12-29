"""TASK-355: a completion signal ends the run only when no eligible task is left.

The tests drive the real picker over the stubbed backlog of
``test_loop_skipped_tasks`` with an agent that ends every iteration with a
well-formed sentinel.
"""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

import pytest
from test_loop_skipped_tasks import (
    _args,
    _install,
    _status,
    _StubTool,
    harness,  # noqa: F401
)

from ralph import loop as loop_module
from ralph.signals import parse_text
from ralph.tools import OnSpawn, ToolResult


def _signal_completion(monkeypatch: pytest.MonkeyPatch, tool: _StubTool) -> None:
    """Make every run of ``tool`` end with the sentinel on its last line."""
    real_run = tool.run

    def run(prompt: str, timeout_sec: int, *, on_spawn: OnSpawn | None = None) -> ToolResult:
        result = real_run(prompt, timeout_sec, on_spawn=on_spawn)
        return replace(result, signals=parse_text("## Task Summary\n\n<promise>COMPLETE</promise>\n"))

    monkeypatch.setattr(tool, "run", run)


@pytest.mark.parametrize("tasks", ["2,1", ""], ids=["whitelist", "default"])
def test_signal_with_an_eligible_task_left_goes_on(
    harness: tuple[Path, list[str]],  # noqa: F811
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    tasks: str,
) -> None:
    """AC #3, #4, #5 — the second task runs after a warning; the signal after it ends the run."""
    tmp_path, picked = harness
    tool = _install(monkeypatch, picked, {"TASK-1": "To Do", "TASK-2": "To Do"}, stuck=set())
    _signal_completion(monkeypatch, tool)
    order = ["TASK-2", "TASK-1"] if tasks else ["TASK-1", "TASK-2"]

    rc = loop_module.run(_args(tasks=tasks), tmp_path)

    assert rc == 0
    assert tool.worked == order
    captured = capsys.readouterr()
    assert captured.err.count("signalled completion") == 1
    assert f"Iteration 1 signalled completion, but {order[1]} is still eligible" in captured.err
    assert "Exit reason:        all tasks done" in captured.out
    assert _status(tmp_path)["state"] == "completed"


def test_signal_with_only_a_skipped_task_left_ends_the_run(
    harness: tuple[Path, list[str]],  # noqa: F811
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """AC #5 — a task this run left in To Do is not eligible, so the signal ends the run."""
    tmp_path, picked = harness
    tool = _install(monkeypatch, picked, {"TASK-1": "To Do"}, stuck={"TASK-1"})
    _signal_completion(monkeypatch, tool)

    rc = loop_module.run(_args(), tmp_path)

    assert rc == 0
    assert tool.worked == ["TASK-1"]
    captured = capsys.readouterr()
    assert "signalled completion" not in captured.err
    assert "Exit reason:        all tasks done" in captured.out
