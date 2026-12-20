"""The task picker against the real backlog CLI (TASK-350).

The mocked tests pin the reader to the ``--json`` shape; these run the
``backlog`` first on PATH, so a CLI whose output drifts from that shape fails
here. Skipped when ``backlog`` is not installed. To try another release, put
it first on PATH (``PATH=/path/to/backlog-2.0.0/bin:$PATH uv run pytest ...``).
"""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

import pytest

from ralph import tasks

pytestmark = pytest.mark.skipif(shutil.which("backlog") is None, reason="backlog CLI not installed")


@pytest.fixture
def project(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """An empty backlog project as the working directory."""
    subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True)
    backlog(tmp_path, "init", "picker", "--defaults")
    monkeypatch.chdir(tmp_path)
    return tmp_path


def backlog(cwd: Path, *args: str) -> None:
    subprocess.run(["backlog", *args], cwd=cwd, capture_output=True, text=True, check=True)


def test_picker_waits_for_dependencies(project: Path) -> None:
    backlog(project, "task", "create", "base")
    backlog(project, "task", "create", "dependent", "--dep", "task-1")
    backlog(project, "task", "create", "free")
    backlog(project, "task", "edit", "1", "-s", "In Progress")

    assert tasks.fetch_task("2") == tasks.BacklogTask(
        id="TASK-2", status="To Do", dependencies=("TASK-1",)
    )
    assert tasks.pick_next_task() == "TASK-3"

    backlog(project, "task", "edit", "1", "-s", "Done")
    assert tasks.pick_next_task() == "TASK-2"


def test_picker_skips_a_task_held_by_someone_else(project: Path) -> None:
    backlog(project, "task", "create", "alice's", "-a", "@alice")
    backlog(project, "task", "create", "agent's", "-a", "@claude")

    assert tasks.pick_next_task(holder="bob") == "TASK-2"
    assert tasks.pick_next_task() == "TASK-2"
    assert tasks.pick_next_task(holder="alice") == "TASK-1"


def test_reader_lists_by_status_and_misses_unknown_ids(project: Path) -> None:
    backlog(project, "task", "create", "one")
    backlog(project, "task", "create", "two")
    backlog(project, "task", "edit", "2", "-s", "Done")

    assert tasks.done_task_ids() == ["TASK-2"]
    assert tasks.count_remaining() == 1
    assert tasks.current_in_progress_task() is None
    assert tasks.fetch_task("99") is None
