"""Unit tests for ``ralph/tasks.py`` (US-003 AC #2)."""

from __future__ import annotations

import json
from collections.abc import Iterable

import pytest

from ralph import tasks


def _task_json(
    task_id: int,
    *,
    schema: int,
    status: str = "To Do",
    dependencies: Iterable[str] = (),
) -> dict[str, object]:
    """One task object as ``backlog ... --json`` prints it (schemaVersion 1 or 2)."""
    task: dict[str, object] = {
        "id": f"TASK-{task_id}",
        "status": status,
        "assignees": [],
        "dependencies": list(dependencies),
    }
    if schema == 1:
        task.update(title="Some title", archived=False, priority="medium", labels=[])
    else:
        task["needsFeedback"] = False
    return task


class FakeBacklog:
    """Stand-in for the ``backlog`` CLI, driving ``_backlog_stdout``."""

    def __init__(
        self,
        todo_ids: Iterable[int],
        details: dict[int, dict[str, object]] | None = None,
        schema: int = 1,
    ) -> None:
        self.todo_ids = list(todo_ids)
        self.details = details or {}
        self.schema = schema
        self.calls: list[list[str]] = []

    def _task(self, tid: int) -> dict[str, object]:
        spec = self.details.get(tid, {})
        status_raw: object = spec.get("status", "To Do")
        deps_raw: object = spec.get("deps", ())
        status = status_raw if isinstance(status_raw, str) else "To Do"
        deps = [str(d) for d in deps_raw] if isinstance(deps_raw, (list, tuple)) else []
        return _task_json(tid, schema=self.schema, status=status, dependencies=deps)

    def __call__(self, args: list[str]) -> str | None:
        self.calls.append(args)
        assert args[-1] == "--json", args
        if args[:3] == ["task", "list", "-s"] and args[3] == "To Do":
            listing = [self._task(i) for i in self.todo_ids]
            return json.dumps({"schemaVersion": self.schema, "kind": "task-list", "tasks": listing})
        if args[0] == "task" and len(args) == 3:
            tid = int(args[1])
            if tid not in self.details:
                return None
            return json.dumps({"schemaVersion": self.schema, "kind": "task-view", "task": self._task(tid)})
        return None


@pytest.fixture(autouse=True)
def fresh_module(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(tasks, "_backlog_stdout", lambda args: None)


@pytest.fixture(params=[1, 2], ids=["schema1", "schema2"])
def schema(request: pytest.FixtureRequest) -> int:
    """Both ``schemaVersion`` values backlog.md prints: 1 (1.57.x) and 2 (2.0.0)."""
    return int(request.param)


def _install_fake(monkeypatch: pytest.MonkeyPatch, fake: FakeBacklog) -> None:
    monkeypatch.setattr(tasks, "_backlog_stdout", fake)


def test_default_picks_lowest_id_with_done_deps(
    monkeypatch: pytest.MonkeyPatch, schema: int
) -> None:
    fake = FakeBacklog(
        todo_ids=[200, 152, 153],
        details={
            150: {"status": "Done", "deps": []},
            152: {"status": "To Do", "deps": ["TASK-150"]},
            153: {"status": "To Do", "deps": ["TASK-152"]},
            200: {"status": "To Do", "deps": ["TASK-150"]},
        },
        schema=schema,
    )
    _install_fake(monkeypatch, fake)
    assert tasks.pick_next_task() == "TASK-152"


def test_default_skips_task_with_pending_dependency(
    monkeypatch: pytest.MonkeyPatch, schema: int
) -> None:
    fake = FakeBacklog(
        todo_ids=[152, 200],
        details={
            150: {"status": "To Do", "deps": []},
            152: {"status": "To Do", "deps": ["TASK-150"]},
            200: {"status": "To Do", "deps": []},
        },
        schema=schema,
    )
    _install_fake(monkeypatch, fake)
    assert tasks.pick_next_task() == "TASK-200"


def test_default_returns_none_when_all_blocked(
    monkeypatch: pytest.MonkeyPatch, schema: int
) -> None:
    fake = FakeBacklog(
        todo_ids=[152, 200],
        details={
            150: {"status": "To Do", "deps": []},
            152: {"status": "To Do", "deps": ["TASK-150"]},
            200: {"status": "To Do", "deps": ["TASK-150"]},
        },
        schema=schema,
    )
    _install_fake(monkeypatch, fake)
    assert tasks.pick_next_task() is None


def test_default_returns_none_on_no_tasks_found(
    monkeypatch: pytest.MonkeyPatch, schema: int
) -> None:
    _install_fake(monkeypatch, FakeBacklog(todo_ids=[], schema=schema))
    assert tasks.pick_next_task() is None


def test_task_with_no_dependencies_picked(
    monkeypatch: pytest.MonkeyPatch, schema: int
) -> None:
    fake = FakeBacklog(
        todo_ids=[152, 153],
        details={
            152: {"status": "To Do", "deps": []},
            153: {"status": "To Do", "deps": []},
        },
        schema=schema,
    )
    _install_fake(monkeypatch, fake)
    assert tasks.pick_next_task() == "TASK-152"


def test_whitelist_picks_first_todo_in_user_order(
    monkeypatch: pytest.MonkeyPatch, schema: int
) -> None:
    """Whitelist REPLACES the lowest-ID rule — user ordering is authoritative."""
    fake = FakeBacklog(
        todo_ids=[],
        details={
            152: {"status": "Done", "deps": []},
            200: {"status": "To Do", "deps": []},
            153: {"status": "To Do", "deps": []},
        },
        schema=schema,
    )
    _install_fake(monkeypatch, fake)
    assert tasks.pick_next_task(["200", "153"]) == "TASK-200"


def test_whitelist_skips_non_todo_entries(monkeypatch: pytest.MonkeyPatch, schema: int) -> None:
    fake = FakeBacklog(
        todo_ids=[],
        details={
            152: {"status": "Done"},
            153: {"status": "In Progress"},
            200: {"status": "To Do"},
        },
        schema=schema,
    )
    _install_fake(monkeypatch, fake)
    assert tasks.pick_next_task(["152", "153", "200"]) == "TASK-200"


def test_whitelist_returns_none_when_all_consumed(
    monkeypatch: pytest.MonkeyPatch, schema: int
) -> None:
    fake = FakeBacklog(
        todo_ids=[],
        details={152: {"status": "Done"}, 153: {"status": "Done"}},
        schema=schema,
    )
    _install_fake(monkeypatch, fake)
    assert tasks.pick_next_task(["152", "153"]) is None


def test_whitelist_does_not_check_dependencies(
    monkeypatch: pytest.MonkeyPatch, schema: int
) -> None:
    """Whitelist mode skips dependency gate — user explicitly chose this task."""
    fake = FakeBacklog(
        todo_ids=[],
        details={
            150: {"status": "To Do"},
            152: {"status": "To Do", "deps": ["TASK-150"]},
        },
        schema=schema,
    )
    _install_fake(monkeypatch, fake)
    assert tasks.pick_next_task(["152"]) == "TASK-152"


def test_whitelist_accepts_task_prefix(monkeypatch: pytest.MonkeyPatch, schema: int) -> None:
    fake = FakeBacklog(
        todo_ids=[], details={152: {"status": "To Do"}}, schema=schema
    )
    _install_fake(monkeypatch, fake)
    assert tasks.pick_next_task(["TASK-152"]) == "TASK-152"


def test_fetch_task_handles_missing(monkeypatch: pytest.MonkeyPatch, schema: int) -> None:
    _install_fake(monkeypatch, FakeBacklog(todo_ids=[], details={}, schema=schema))
    assert tasks.fetch_task("999") is None


def test_fetch_task_parses_multi_dependency(
    monkeypatch: pytest.MonkeyPatch, schema: int
) -> None:
    fake = FakeBacklog(
        todo_ids=[],
        details={
            152: {"status": "To Do", "deps": ["TASK-150", "TASK-149"]},
        },
        schema=schema,
    )
    _install_fake(monkeypatch, fake)
    task = tasks.fetch_task("152")
    assert task is not None
    assert task.dependencies == ("TASK-150", "TASK-149")


def test_current_in_progress_task_returns_first_id(
    monkeypatch: pytest.MonkeyPatch, schema: int
) -> None:
    """TASK-200: re-derive current_task from the In Progress list (bash:849);
    the first listed TASK id wins, matching ``head -1``."""
    listing = [
        _task_json(9, schema=schema, status="In Progress"),
        _task_json(12, schema=schema, status="In Progress"),
    ]
    payload = json.dumps({"schemaVersion": schema, "kind": "task-list", "tasks": listing})
    monkeypatch.setattr(tasks, "_backlog_stdout", lambda args: payload)
    assert tasks.current_in_progress_task() == "TASK-9"


def test_current_in_progress_task_none_when_empty(
    monkeypatch: pytest.MonkeyPatch, schema: int
) -> None:
    payload = json.dumps({"schemaVersion": schema, "kind": "task-list", "tasks": []})
    monkeypatch.setattr(tasks, "_backlog_stdout", lambda args: payload)
    assert tasks.current_in_progress_task() is None


def test_list_tasks_is_none_when_the_output_is_not_json(monkeypatch: pytest.MonkeyPatch) -> None:
    """A CLI without ``--json`` prints its plain listing; the reader refuses it."""
    monkeypatch.setattr(tasks, "_backlog_stdout", lambda args: "To Do:\n  TASK-1 - a\n")
    assert tasks.list_tasks("To Do") is None
    assert tasks.pick_next_task() is None
