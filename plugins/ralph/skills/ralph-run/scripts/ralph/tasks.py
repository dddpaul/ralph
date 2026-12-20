"""Backlog task picker — chooses the next iteration's target task.

Two modes, matching ``ralph.sh``:

* **Default**: query ``backlog task list -s "To Do" --json``, then iterate
  candidates in ascending numeric ID order. Return the first candidate
  whose dependencies are all in ``Done`` status. Bash relied on the agent
  to enforce dependency order; the Python port pins it explicitly so the
  loop cannot launch a blocked task even if the agent is misbehaving.
  Candidates held by someone else are skipped too: a task whose
  ``assignees`` name anyone besides the holder and ``@claude`` is taken. A
  bare ``@claude`` counts as unassigned.

* **Whitelist (``--tasks``)**: iterate the user-supplied IDs in the order
  they were given, return the first one still in ``To Do``. This REPLACES
  the lowest-ID rule — the user's order wins. Mirrors lines 731-744 of
  ``ralph.sh``.

Both modes skip the IDs in ``exclude`` — tasks an earlier iteration of the
same run left in ``To Do`` (TASK-324).

Both modes return ``None`` when no candidate is available, which the
orchestrator surfaces as ``EXIT_REASON="all tasks done"``.

Every read goes through ``--json`` (TASK-350): ``backlog task <id> --json``
prints ``{"schemaVersion": N, "kind": "task-view", "task": {...}}`` and
``backlog task list -s <status> --json`` prints ``{..., "kind": "task-list",
"tasks": [...]}``. Only ``id``, ``status``, ``assignees`` and ``dependencies``
are read, and any ``schemaVersion`` is accepted. The ``--plain`` layout is not
parsed: no backlog.md prints the dependency list on a line of its own, and
2.0.0 joins the status and assignee fields into one line.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
from collections.abc import Collection
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class BacklogTask:
    """Subset of a backlog task surfaced to the picker."""

    id: str
    status: str
    dependencies: tuple[str, ...]
    assignees: tuple[str, ...] = ()


_TASK_ID_RE = re.compile(r"\bTASK-(\d+)\b", re.IGNORECASE)

UNASSIGNED_ASSIGNEE = "claude"
"""A bare ``@claude`` assignee is the agent itself, so it holds nothing."""

MIN_BACKLOG_VERSION = "1.49.0"
"""The oldest backlog.md whose ``--json`` output carries the fields read here."""


def _backlog_stdout(args: list[str]) -> str | None:
    """Return the stdout of ``backlog <args>``, or ``None`` if it is missing or fails."""
    try:
        result = subprocess.run(
            ["backlog", *args],
            capture_output=True,
            text=True,
            check=False,
        )
    except FileNotFoundError:
        return None
    return result.stdout if result.returncode == 0 else None


def backlog_json(args: list[str]) -> dict[str, object] | None:
    """Run ``backlog <args> --json`` and return the parsed JSON object.

    Returns ``None`` when the CLI is missing, exits non-zero (a missing task
    exits 1), or prints something other than a JSON object.
    """
    out = _backlog_stdout([*args, "--json"])
    if out is None:
        return None
    try:
        payload: object = json.loads(out)
    except ValueError:
        return None
    return payload if isinstance(payload, dict) else None


def _task_id(raw: object) -> str | None:
    match = _TASK_ID_RE.fullmatch(str(raw).strip())
    return f"TASK-{match.group(1)}" if match else None


def _str_list(raw: object) -> list[str]:
    return [str(item) for item in raw] if isinstance(raw, list) else []


def _normalize_assignee(raw: str) -> str:
    return raw.strip().strip("'\"").lstrip("@").strip()


def task_from_json(raw: object) -> BacklogTask | None:
    """Build a ``BacklogTask`` from one task object of the ``--json`` output."""
    if not isinstance(raw, dict):
        return None
    tid = _task_id(raw.get("id", ""))
    if tid is None:
        return None
    status = raw.get("status")
    dependencies = (_task_id(dep) for dep in _str_list(raw.get("dependencies")))
    assignees = (_normalize_assignee(name) for name in _str_list(raw.get("assignees")))
    return BacklogTask(
        id=tid,
        status=status if isinstance(status, str) else "",
        dependencies=tuple(dep for dep in dependencies if dep),
        assignees=tuple(name for name in assignees if name),
    )


def list_tasks(status: str) -> list[BacklogTask] | None:
    """Return the tasks ``backlog task list -s <status> --json`` prints.

    Returns ``None`` when the listing fails or is not JSON in the CLI's shape.
    """
    payload = backlog_json(["task", "list", "-s", status])
    raw_tasks = payload.get("tasks") if payload is not None else None
    if not isinstance(raw_tasks, list):
        return None
    found = (task_from_json(raw) for raw in raw_tasks)
    return [task for task in found if task is not None]


def resolve_holder(cwd: Path | None = None) -> str | None:
    """Return the holder: ``SHARED_BACKLOG_HOLDER``, else ``git config ralph.holder``.

    ``cwd`` is the clone whose git config is read (default: the current
    directory). Returns ``None`` when neither is set; every real assignee then
    counts as someone else.
    """
    env_holder = _normalize_assignee(os.environ.get("SHARED_BACKLOG_HOLDER", ""))
    if env_holder:
        return env_holder
    try:
        result = subprocess.run(
            ["git", "config", "--get", "ralph.holder"],
            cwd=cwd,
            capture_output=True,
            text=True,
            check=False,
        )
    except FileNotFoundError:
        return None
    return _normalize_assignee(result.stdout) or None


def held_by_other(task: BacklogTask, holder: str | None) -> bool:
    """Return True when ``task`` has an assignee besides ``holder`` and ``@claude``."""
    own = {UNASSIGNED_ASSIGNEE}
    if holder:
        own.add(_normalize_assignee(holder))
    return any(name not in own for name in task.assignees)


def _sorted_ids(status: str) -> list[str]:
    """Return the ``status`` task IDs, unique, in ascending numeric order."""
    ids = {task.id for task in list_tasks(status) or []}
    return sorted(ids, key=lambda tid: int(tid.removeprefix("TASK-")))


def _list_todo_ids() -> list[str]:
    """Return ``To Do`` task IDs in ascending numeric order."""
    return _sorted_ids("To Do")


def done_task_ids() -> list[str]:
    """Return all ``Done`` task IDs in ascending numeric order.

    Used by the orchestrator's iteration loop to compute the DONE_BEFORE /
    DONE_AFTER diff that populates ``StatusFile.tasks_done``. Bash uses
    ``backlog task list -s "Done" --plain | grep -o 'TASK-[0-9]*' | sort -u``.
    """
    return _sorted_ids("Done")


def current_in_progress_task() -> str | None:
    """Return the first ``In Progress`` task ID, or ``None`` if none exist.

    Mirrors ``ralph.sh:849``::

        CURRENT_TASK=$(backlog task list -s 'In Progress' --plain \
            | grep -o 'TASK-[0-9]*' | head -1)

    The bash orchestrator re-derived ``current_task`` from the live In
    Progress list after every iteration, so the status file nulled it once
    the picked task moved to Done. The Python port had left ``current_task``
    stuck at the last-picked task; this restores the null-clearing contract
    the ``ralph-status`` / ``ralph-status-watch`` skills read (TASK-200).
    """
    in_progress = list_tasks("In Progress")
    return in_progress[0].id if in_progress else None


def count_remaining(whitelist: list[str] | None = None) -> int:
    """Return the count of ``To Do`` tasks; honors whitelist when provided.

    Mirrors ``count_remaining_tasks()`` in ``ralph.sh:347-367``.
    """
    if whitelist:
        count = 0
        for raw in whitelist:
            task = fetch_task(raw)
            if task is not None and task.status == "To Do":
                count += 1
        return count
    return len(_list_todo_ids())


def fetch_task(task_id: str) -> BacklogTask | None:
    """Resolve ``task_id`` to a ``BacklogTask`` via ``backlog task <id> --json``.

    Accepts either a bare numeric ``"152"`` or a ``"TASK-152"`` form. Returns
    ``None`` when the task is missing or the CLI is unavailable.
    """
    numeric = task_id.removeprefix("TASK-")
    payload = backlog_json(["task", numeric])
    return task_from_json(payload.get("task")) if payload is not None else None


def _all_dependencies_done(task: BacklogTask) -> bool:
    for dep in task.dependencies:
        dep_task = fetch_task(dep)
        if dep_task is None or dep_task.status != "Done":
            return False
    return True


def pick_next_task(
    whitelist: list[str] | None = None,
    holder: str | None = None,
    exclude: Collection[str] = (),
) -> str | None:
    """Return the next task ID the orchestrator should run, or ``None``.

    Args:
        whitelist: Optional list of task IDs (``"152"`` or ``"TASK-152"``)
            in the order the user supplied via ``--tasks``. When present,
            the first whitelist entry still in ``To Do`` wins and the
            dependency rule is NOT applied — the user's hand-picked order
            is authoritative. The bash port behaves the same way at
            ``ralph.sh:731-744``.
        holder: The run's holder (see :func:`resolve_holder`). In default
            mode a candidate assigned to anyone besides the holder and
            ``@claude`` is skipped.
        exclude: ``TASK-N`` IDs never returned, in both modes. The loop
            passes the tasks an earlier iteration of this run left in
            ``To Do`` so they are not picked again.
    """
    if whitelist:
        for raw in whitelist:
            if f"TASK-{raw.removeprefix('TASK-')}" in exclude:
                continue
            task = fetch_task(raw)
            if task is not None and task.status == "To Do":
                return task.id
        return None

    for tid in _list_todo_ids():
        if tid in exclude:
            continue
        task = fetch_task(tid)
        if task is None or held_by_other(task, holder):
            continue
        if _all_dependencies_done(task):
            return task.id
    return None
