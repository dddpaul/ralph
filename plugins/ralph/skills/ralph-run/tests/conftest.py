"""Pytest fixtures shared by US-002 unit + parity tests."""

from __future__ import annotations

import json
import os
import shutil
import stat
from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[3]
SCRIPTS_DIR = REPO_ROOT / "skills" / "ralph-run" / "scripts"
BASH_PREFLIGHT = SCRIPTS_DIR / "preflight.sh"
BASH_WAIT_HEARTBEAT = SCRIPTS_DIR / "wait-heartbeat.sh"
BASH_USAGE_CHECK = SCRIPTS_DIR / "usage-check.sh"
USER_SETTINGS_FRAGMENT = REPO_ROOT / "user-settings.json"
SYS_PATH = "/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin"


def _make_executable(path: Path) -> None:
    path.chmod(path.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)


def write_mock_bin(bin_dir: Path, name: str, body: str) -> Path:
    """Write a bash script under ``bin_dir/name`` and make it executable."""
    bin_dir.mkdir(parents=True, exist_ok=True)
    script = bin_dir / name
    script.write_text(f"#!/bin/bash\n{body}\n")
    _make_executable(script)
    return script


def backlog_json_body(
    todo: Iterable[int] = (1,), statuses: dict[int, str] | None = None, schema: int = 1
) -> str:
    """Body of a mock ``backlog`` that answers ``--json`` in the CLI's shape.

    ``task list ... --json`` lists ``todo`` as To Do tasks; ``task <id> --json``
    prints the task with its ``statuses`` entry, or exits 1 for an unknown id
    the way a real missing task does. ``--version`` prints ``1.57.4``.
    """

    def task(tid: int, status: str) -> dict[str, object]:
        return {"id": f"TASK-{tid}", "title": "Test", "status": status, "assignees": [], "dependencies": []}

    listing = {"schemaVersion": schema, "kind": "task-list", "tasks": [task(t, "To Do") for t in todo]}
    lines = [
        '[ "$1" = --version ] && { echo 1.57.4; exit 0; }',
        f"[ \"$2\" = list ] && {{ echo '{json.dumps(listing)}'; exit 0; }}",
    ]
    for tid, status in (statuses or {}).items():
        view = {"schemaVersion": schema, "kind": "task-view", "task": task(tid, status)}
        lines.append(f"[ \"$2\" = {tid} ] && {{ echo '{json.dumps(view)}'; exit 0; }}")
    lines.append('echo "Task $2 not found." >&2; exit 1')
    return "\n".join(lines)


@dataclass(frozen=True)
class PreflightFixture:
    project_dir: Path
    bin_dir: Path
    ralph_sh: Path
    path_value: str
    claude_config_dir: Path

    def env(self, **extra: str) -> dict[str, str]:
        base = {
            "PATH": self.path_value,
            "HOME": str(self.project_dir),
            "CLAUDE_CONFIG_DIR": str(self.claude_config_dir),
            "LANG": "C",
            "LC_ALL": "C",
        }
        if "TMPDIR" in os.environ:
            base["TMPDIR"] = os.environ["TMPDIR"]
        base.update(extra)
        return base


@pytest.fixture
def preflight_fixture(tmp_path: Path) -> Iterator[PreflightFixture]:
    project_dir = tmp_path / "project"
    (project_dir / "backlog").mkdir(parents=True)
    bin_dir = project_dir / "bin"
    bin_dir.mkdir()
    ralph_sh = project_dir / "ralph.sh"
    ralph_sh.write_text("#!/bin/bash\necho hello\n")
    _make_executable(ralph_sh)
    path_value = f"{bin_dir}:{SYS_PATH}"
    # User settings already hold the plugin fragment, so preflight's
    # user-settings check stays silent unless a test says otherwise.
    claude_config_dir = tmp_path / "claude-config"
    claude_config_dir.mkdir()
    shutil.copyfile(USER_SETTINGS_FRAGMENT, claude_config_dir / "settings.json")
    yield PreflightFixture(project_dir, bin_dir, ralph_sh, path_value, claude_config_dir)
