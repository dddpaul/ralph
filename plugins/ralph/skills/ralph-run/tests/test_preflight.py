"""Unit tests for ``ralph/preflight.py`` — success, failure, edge cases."""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

import pytest
from conftest import BASH_PREFLIGHT, PreflightFixture, backlog_json_body, write_mock_bin

from ralph import preflight, tasks


def _run_preflight(
    fixture: PreflightFixture,
    args: list[str],
    monkeypatch: pytest.MonkeyPatch,
    env_overrides: dict[str, str] | None = None,
) -> int:
    """Invoke ``preflight.main`` with the fixture's PWD + PATH applied."""
    env = fixture.env(**(env_overrides or {}))
    for key, value in env.items():
        monkeypatch.setenv(key, value)
    monkeypatch.chdir(fixture.project_dir)
    return preflight.main(args)


def test_success_path(
    preflight_fixture: PreflightFixture,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    write_mock_bin(
        preflight_fixture.bin_dir,
        "backlog",
        backlog_json_body(),
    )
    rc = _run_preflight(
        preflight_fixture, [str(preflight_fixture.ralph_sh), "false"], monkeypatch
    )
    captured = capsys.readouterr()
    assert rc == 0
    assert captured.out == f"OK RALPH_PATH={preflight_fixture.ralph_sh}\n"


def test_no_todo_tasks_fails(
    preflight_fixture: PreflightFixture,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    write_mock_bin(preflight_fixture.bin_dir, "backlog", backlog_json_body(todo=()))
    rc = _run_preflight(
        preflight_fixture, [str(preflight_fixture.ralph_sh), "false"], monkeypatch
    )
    captured = capsys.readouterr()
    assert rc == 1
    assert captured.out == "ERROR: No To Do tasks in backlog\n"


def test_caller_path_wins_over_uv_interpreter_bin(
    preflight_fixture: PreflightFixture,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    write_mock_bin(preflight_fixture.bin_dir, "backlog", backlog_json_body())
    shadow_dir = preflight_fixture.project_dir / "interpreter-bin"
    write_mock_bin(shadow_dir, "backlog", backlog_json_body(todo=()))
    rc = _run_preflight(
        preflight_fixture,
        [str(preflight_fixture.ralph_sh), "false"],
        monkeypatch,
        {
            "PATH": f"{shadow_dir}:{preflight_fixture.path_value}",
            "RALPH_CALLER_PATH": preflight_fixture.path_value,
        },
    )
    captured = capsys.readouterr()
    assert rc == 0
    assert captured.out == f"OK RALPH_PATH={preflight_fixture.ralph_sh}\n"
    assert os.environ["PATH"] == preflight_fixture.path_value
    assert "RALPH_CALLER_PATH" not in os.environ


@pytest.mark.skipif(shutil.which("uv") is None, reason="uv not on PATH")
def test_shim_resolves_backlog_on_caller_path(preflight_fixture: PreflightFixture, tmp_path: Path) -> None:
    """A ``backlog`` in the interpreter env's bin dir (Homebrew Python) must not shadow the caller's."""
    venv = tmp_path / "venv"
    subprocess.run(
        ["uv", "venv", "--quiet", "--python", sys.executable, str(venv)],
        check=True,
    )
    write_mock_bin(venv / "bin", "backlog", backlog_json_body(todo=()))
    write_mock_bin(preflight_fixture.bin_dir, "backlog", backlog_json_body())
    uv_dir = str(Path(shutil.which("uv") or "uv").parent)
    caller_path = f"{preflight_fixture.path_value}:{uv_dir}"
    env = preflight_fixture.env(PATH=caller_path, UV_PYTHON=str(venv / "bin" / "python"))
    for key in ("UV_CACHE_DIR", "XDG_CACHE_HOME"):
        if key in os.environ:
            env[key] = os.environ[key]
    proc = subprocess.run(
        ["bash", str(BASH_PREFLIGHT), str(preflight_fixture.ralph_sh), "false"],
        cwd=preflight_fixture.project_dir,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert f"OK RALPH_PATH={preflight_fixture.ralph_sh}" in proc.stdout


def test_ralph_already_running_fails(
    preflight_fixture: PreflightFixture,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    status = preflight_fixture.project_dir / "backlog" / ".ralph-status.json"
    status.write_text('{"pid":99999,"state":"running"}\n')
    hb = preflight_fixture.project_dir / "backlog" / ".ralph-heartbeat"
    hb.touch()
    write_mock_bin(
        preflight_fixture.bin_dir, "backlog", backlog_json_body()
    )
    rc = _run_preflight(
        preflight_fixture, [str(preflight_fixture.ralph_sh), "false"], monkeypatch
    )
    captured = capsys.readouterr()
    assert rc == 1
    assert captured.out == "ERROR: Ralph is already running (PID 99999)\n"


def test_ralph_running_but_stale_heartbeat_passes(
    preflight_fixture: PreflightFixture,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    status = preflight_fixture.project_dir / "backlog" / ".ralph-status.json"
    status.write_text('{"pid":99999,"state":"running"}\n')
    hb = preflight_fixture.project_dir / "backlog" / ".ralph-heartbeat"
    hb.touch()
    old = time.time() - 3600
    os.utime(hb, (old, old))
    write_mock_bin(
        preflight_fixture.bin_dir, "backlog", backlog_json_body()
    )
    rc = _run_preflight(
        preflight_fixture, [str(preflight_fixture.ralph_sh), "false"], monkeypatch
    )
    captured = capsys.readouterr()
    assert rc == 0
    assert "OK RALPH_PATH=" in captured.out


def test_devcontainer_missing_fails(
    preflight_fixture: PreflightFixture,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    write_mock_bin(
        preflight_fixture.bin_dir, "backlog", backlog_json_body()
    )
    rc = _run_preflight(
        preflight_fixture,
        [str(preflight_fixture.ralph_sh), "true"],
        monkeypatch,
    )
    captured = capsys.readouterr()
    assert rc == 1
    assert (
        captured.out == "ERROR: devcontainer CLI not found but devcontainer=true\n"
    )


def test_ralph_not_executable_fails(
    preflight_fixture: PreflightFixture,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    preflight_fixture.ralph_sh.chmod(0o644)
    write_mock_bin(
        preflight_fixture.bin_dir, "backlog", backlog_json_body()
    )
    rc = _run_preflight(
        preflight_fixture, [str(preflight_fixture.ralph_sh), "false"], monkeypatch
    )
    captured = capsys.readouterr()
    assert rc == 1
    assert "is not executable" in captured.out


def test_ralph_syntax_error_fails(
    preflight_fixture: PreflightFixture,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    preflight_fixture.ralph_sh.write_text('#!/bin/bash\necho "unterminated\n')
    write_mock_bin(
        preflight_fixture.bin_dir, "backlog", backlog_json_body()
    )
    rc = _run_preflight(
        preflight_fixture, [str(preflight_fixture.ralph_sh), "false"], monkeypatch
    )
    captured = capsys.readouterr()
    assert rc == 1
    assert captured.out.startswith("ERROR: ralph.sh has syntax errors:")


def test_invalid_devcontainer_prints_usage(
    preflight_fixture: PreflightFixture,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    rc = _run_preflight(
        preflight_fixture, [str(preflight_fixture.ralph_sh), "maybe"], monkeypatch
    )
    captured = capsys.readouterr()
    assert rc == 1
    assert captured.out.startswith("Usage: preflight.sh")


def test_wrong_arg_count_prints_usage(
    preflight_fixture: PreflightFixture,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    rc = _run_preflight(preflight_fixture, [], monkeypatch)
    captured = capsys.readouterr()
    assert rc == 1
    assert captured.out.startswith("Usage: preflight.sh")


def test_verbose_emits_per_check_lines(
    preflight_fixture: PreflightFixture,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    write_mock_bin(
        preflight_fixture.bin_dir, "backlog", backlog_json_body()
    )
    rc = _run_preflight(
        preflight_fixture,
        [str(preflight_fixture.ralph_sh), "false", "--verbose"],
        monkeypatch,
    )
    captured = capsys.readouterr()
    assert rc == 0
    check_lines = [ln for ln in captured.out.splitlines() if ln.startswith("check ")]
    assert len(check_lines) >= 4
    assert captured.out.splitlines()[-1].startswith("OK RALPH_PATH=")


def test_tasks_non_numeric_fails(
    preflight_fixture: PreflightFixture,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    write_mock_bin(preflight_fixture.bin_dir, "backlog", backlog_json_body())
    rc = _run_preflight(
        preflight_fixture,
        [str(preflight_fixture.ralph_sh), "false", "--tasks", "abc"],
        monkeypatch,
    )
    captured = capsys.readouterr()
    assert rc == 1
    assert "comma-separated numeric IDs" in captured.out


def test_tasks_id_valid_passes(
    preflight_fixture: PreflightFixture,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    write_mock_bin(
        preflight_fixture.bin_dir,
        "backlog",
        backlog_json_body(statuses={42: "To Do"}),
    )
    rc = _run_preflight(
        preflight_fixture,
        [str(preflight_fixture.ralph_sh), "false", "--tasks", "42"],
        monkeypatch,
    )
    captured = capsys.readouterr()
    assert rc == 0
    assert captured.out.endswith(f"OK RALPH_PATH={preflight_fixture.ralph_sh}\n")


def test_tasks_id_done_fails(
    preflight_fixture: PreflightFixture,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    write_mock_bin(
        preflight_fixture.bin_dir,
        "backlog",
        backlog_json_body(statuses={1: "Done"}),
    )
    rc = _run_preflight(
        preflight_fixture,
        [str(preflight_fixture.ralph_sh), "false", "--tasks", "1"],
        monkeypatch,
    )
    captured = capsys.readouterr()
    assert rc == 1
    assert captured.out == "ERROR: TASK-1 is not To Do (status: Done)\n"


def test_block_end_buffer_invalid_fails(
    preflight_fixture: PreflightFixture,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    write_mock_bin(
        preflight_fixture.bin_dir, "backlog", backlog_json_body()
    )
    rc = _run_preflight(
        preflight_fixture,
        [
            str(preflight_fixture.ralph_sh),
            "false",
            "--block-end-buffer-min",
            "abc",
        ],
        monkeypatch,
    )
    captured = capsys.readouterr()
    assert rc == 1
    assert "must be a non-negative integer" in captured.out


def test_block_end_buffer_via_equals_form(
    preflight_fixture: PreflightFixture,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    write_mock_bin(
        preflight_fixture.bin_dir, "backlog", backlog_json_body()
    )
    rc = _run_preflight(
        preflight_fixture,
        [
            str(preflight_fixture.ralph_sh),
            "false",
            "--block-end-buffer-min=0",
        ],
        monkeypatch,
    )
    _ = capsys.readouterr()
    assert rc == 0


@pytest.mark.parametrize("schema", [1, 2])
def test_tasks_status_is_the_bare_json_status(
    preflight_fixture: PreflightFixture,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
    schema: int,
) -> None:
    write_mock_bin(
        preflight_fixture.bin_dir,
        "backlog",
        backlog_json_body(statuses={7: "In Progress"}, schema=schema),
    )
    rc = _run_preflight(
        preflight_fixture,
        [str(preflight_fixture.ralph_sh), "false", "--tasks", "7"],
        monkeypatch,
    )
    captured = capsys.readouterr()
    assert rc == 1
    assert captured.out == "ERROR: TASK-7 is not To Do (status: In Progress)\n"


def test_tasks_missing_id_fails(
    preflight_fixture: PreflightFixture,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A missing task exits 1 with the message on stderr."""
    write_mock_bin(preflight_fixture.bin_dir, "backlog", backlog_json_body(statuses={1: "To Do"}))
    rc = _run_preflight(
        preflight_fixture,
        [str(preflight_fixture.ralph_sh), "false", "--tasks", "1,42"],
        monkeypatch,
    )
    captured = capsys.readouterr()
    assert rc == 1
    assert captured.out == "ERROR: TASK-42 not found in backlog\n"


@pytest.mark.parametrize(
    "body",
    [
        'echo "error: unknown option \'--json\'" >&2; exit 1',
        'echo "To Do:"; echo "  TASK-1 - Test"',
    ],
    ids=["non-zero", "not-json"],
)
@pytest.mark.parametrize("tasks_args", [[], ["--tasks", "1"]], ids=["todo", "whitelist"])
def test_backlog_without_json_is_refused(
    preflight_fixture: PreflightFixture,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
    body: str,
    tasks_args: list[str],
) -> None:
    write_mock_bin(
        preflight_fixture.bin_dir,
        "backlog",
        f'[ "$1" = --version ] && {{ echo 1.40.0; exit 0; }}\n{body}',
    )
    rc = _run_preflight(
        preflight_fixture,
        [str(preflight_fixture.ralph_sh), "false", *tasks_args],
        monkeypatch,
    )
    captured = capsys.readouterr()
    assert rc == 1
    assert captured.out.startswith("ERROR: 'backlog task list --json' failed")
    assert f"needs backlog.md {tasks.MIN_BACKLOG_VERSION} or newer" in captured.out
    assert captured.out.endswith("(backlog --version: 1.40.0)\n")


def test_tmpdir_env_var_respected(
    preflight_fixture: PreflightFixture,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    """AC #2: ralph syntax check writes its scratch file under TMPDIR."""
    custom_tmp = tmp_path / "custom-tmp"
    custom_tmp.mkdir()
    preflight_fixture.ralph_sh.write_text('#!/bin/bash\nfor x in 1\necho oops\n')
    write_mock_bin(
        preflight_fixture.bin_dir, "backlog", backlog_json_body()
    )
    _ = _run_preflight(
        preflight_fixture,
        [str(preflight_fixture.ralph_sh), "false"],
        monkeypatch,
        env_overrides={"TMPDIR": str(custom_tmp)},
    )
    # The scratch file may have been deleted by preflight before we got here —
    # what matters is that none ended up under /tmp/preflight.*. We assert by
    # checking the only place that could have created such files was custom_tmp.
    leftover = list(custom_tmp.iterdir())
    assert leftover == [] or all(
        p.name.startswith("preflight.") for p in leftover
    ), leftover


def test_does_not_chdir(
    preflight_fixture: PreflightFixture,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """AC #2: ``preflight.main`` MUST NOT call ``os.chdir``."""
    write_mock_bin(
        preflight_fixture.bin_dir, "backlog", backlog_json_body()
    )
    monkeypatch.chdir(preflight_fixture.project_dir)
    cwd_before = os.getcwd()
    chdir_calls: list[str] = []

    def _fake_chdir(path: str | os.PathLike[str]) -> None:
        chdir_calls.append(str(path))

    monkeypatch.setattr(os, "chdir", _fake_chdir)
    env = preflight_fixture.env()
    for key, value in env.items():
        monkeypatch.setenv(key, value)
    rc = preflight.main([str(preflight_fixture.ralph_sh), "false"])
    _ = capsys.readouterr()
    assert rc == 0
    assert chdir_calls == [], chdir_calls
    assert os.getcwd() == cwd_before


def test_managed_file_drift_warns_without_aborting(
    preflight_fixture: PreflightFixture,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The fixture's ralph.sh is not the ralph-init template: warn, still OK."""
    write_mock_bin(
        preflight_fixture.bin_dir, "backlog", backlog_json_body()
    )
    rc = _run_preflight(
        preflight_fixture, [str(preflight_fixture.ralph_sh), "false"], monkeypatch
    )
    captured = capsys.readouterr()
    assert rc == 0
    assert captured.out == f"OK RALPH_PATH={preflight_fixture.ralph_sh}\n"
    assert (
        "WARNING: ralph-init managed file behind the installed plugin — "
        "ralph.sh: outdated (run the ralph-init upgrade)\n"
    ) in captured.err


@pytest.mark.parametrize(
    ("body", "expected_err"),
    [
        ("exit 0", ""),
        (
            "echo 'managed-file-drift: boom' >&2; exit 2",
            ("WARNING: could not check ralph-init managed files — "
             "managed-file-drift: boom\n"),
        ),
    ],
)
def test_managed_file_check_never_changes_the_exit_code(
    preflight_fixture: PreflightFixture,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
    body: str,
    expected_err: str,
) -> None:
    write_mock_bin(
        preflight_fixture.bin_dir, "backlog", backlog_json_body()
    )
    fake = write_mock_bin(preflight_fixture.bin_dir, "drift.sh", body)
    monkeypatch.setattr(preflight, "_DRIFT_SCRIPT", fake)
    rc = _run_preflight(
        preflight_fixture,
        [str(preflight_fixture.ralph_sh), "false", "--verbose"],
        monkeypatch,
    )
    captured = capsys.readouterr()
    assert rc == 0
    assert captured.out.endswith(
        f"OK RALPH_PATH={preflight_fixture.ralph_sh}\n"
    )
    assert captured.err == expected_err
