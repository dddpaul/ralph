"""Headings follow the working language, and upgrade's patch for old projects (TASK-354).

The docs conventions told projects to write headings in English "(naming-guard)",
but that guard checks only backlog titles and branch names. The sentence sits
below ``## Project-Specific``, which ``ralph upgrade`` never touches, so
``scripts/english-headings-sentence.sh`` finds the exact old sentence
(``check``) and prints the file with the new one (``patch``); SKILL.md writes it
only on a yes.
"""

from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path

import pytest
from devcontainer_config import REPO_ROOT

SKILL_DIR = REPO_ROOT / "plugins/ralph/skills/ralph-init"
SCRIPT = SKILL_DIR / "scripts/english-headings-sentence.sh"
SKILL_MD = SKILL_DIR / "SKILL.md"
CONVENTIONS = SKILL_DIR / "templates/root/CLAUDE.conventions.docs.md"
RULES = SKILL_DIR / "rules/task-reviewer-rules.docs.md"
OLD = (
    "Headings are in English (naming-guard); "
    "everything else is prose in the working language."
)
NEW = (
    "Headings are written in the working language too; only backlog artifact titles "
    "(their filenames are derived from them) and branch names must be ASCII (naming-guard)."
)
PROJECT = f"""\
# Agent Instructions

## Project-Specific

### Terminology discipline

Документы — на рабочем языке. {OLD} Apply this proactively.

- **Keep-list** \\n & 100% `$HOME`\t
"""


def run(
    mode: str, path: Path, env: dict[str, str] | None = None
) -> subprocess.CompletedProcess[bytes]:
    return subprocess.run(
        ["bash", str(SCRIPT), mode, str(path)],
        capture_output=True,
        check=False,
        env=env,
    )


def write(tmp_path: Path, data: bytes) -> Path:
    path = tmp_path / "CLAUDE.md"
    path.write_bytes(data)
    return path


def test_template_and_rule_use_the_working_language() -> None:
    text = CONVENTIONS.read_text("utf-8")
    assert "Headings are in English" not in text
    assert text.count(NEW) == 1
    rules = RULES.read_text("utf-8")
    r9 = rules[rules.index("## R-DOCS-9") :]
    assert "Headings stay English" not in r9
    assert "The report's headings are in the working language too" in r9


def test_check_reports_the_old_sentence(tmp_path: Path) -> None:
    out = run("check", write(tmp_path, PROJECT.encode()))
    assert out.returncode == 1, out.stderr
    (line,) = out.stdout.decode().splitlines()
    assert line.startswith("line 7: ")


@pytest.mark.parametrize(
    "text",
    [
        PROJECT.replace(OLD, NEW),
        PROJECT.replace(OLD, "Headings are in English (naming-guard); prose is not."),
        PROJECT.replace(OLD, OLD.replace("; ", ";\n")),
        "# Agent Instructions\n\n## Project-Specific\n",
        "",
    ],
    ids=("new", "reworded", "wrapped", "no-section", "empty"),
)
def test_other_files_are_left_alone(tmp_path: Path, text: str) -> None:
    path = write(tmp_path, text.encode())
    check = run("check", path)
    assert (check.returncode, check.stdout) == (0, b""), check.stderr
    patch = run("patch", path)
    assert (patch.returncode, patch.stdout) == (1, b"")


@pytest.mark.parametrize("awk", ["default", "mawk"])
@pytest.mark.parametrize(
    "data",
    [
        PROJECT.encode(),
        PROJECT.replace("\n", "\r\n").encode(),
        PROJECT.rstrip("\n").encode(),
        PROJECT.encode() + b"\n\n",
        PROJECT.encode() + b"\xff\xfe stray bytes\n",
        OLD.encode(),
    ],
    ids=("lf", "crlf", "no-final-newline", "blank-tail", "non-utf8", "only"),
)
def test_patch_replaces_only_the_sentence(
    tmp_path: Path, data: bytes, awk: str
) -> None:
    env = dict(os.environ)
    if awk == "mawk":
        mawk = shutil.which("mawk")
        if mawk is None:
            pytest.skip("mawk not installed")
        bindir = tmp_path / "bin"
        bindir.mkdir()
        (bindir / "awk").symlink_to(mawk)
        env["PATH"] = f"{bindir}{os.pathsep}{env['PATH']}"
    path = write(tmp_path, data)
    out = run("patch", path, env)
    assert out.returncode == 0, out.stderr
    assert out.stdout == data.replace(OLD.encode(), NEW.encode())
    # Confirm-only: the script prints, SKILL.md writes on a yes.
    assert path.read_bytes() == data
    path.write_bytes(out.stdout)
    assert run("check", path, env).returncode == 0
    again = run("patch", path, env)
    assert (again.returncode, again.stdout) == (1, b"")
    assert path.read_bytes() == out.stdout


@pytest.mark.parametrize(
    "args", [[], ["check"], ["fix", "CLAUDE.md"], ["check", "/nonexistent"]]
)
def test_usage_and_read_errors_exit_2(args: list[str]) -> None:
    out = subprocess.run(["bash", str(SCRIPT), *args], capture_output=True, check=False)
    assert (out.returncode, out.stdout) == (2, b"")


def test_skill_md_wires_the_check_and_the_offer() -> None:
    text = SKILL_MD.read_text("utf-8")
    upgrade = text[text.index("## Upgrade Mode") :]
    u2 = upgrade[upgrade.index("### U2") : upgrade.index("### U3")]
    u3 = upgrade[upgrade.index("### U3") : upgrade.index("### U4")]
    u4 = upgrade[upgrade.index("### U4") : upgrade.index("### U4.5")]
    u5 = upgrade[upgrade.index("### U5") :]
    assert "english-headings-sentence.sh check CLAUDE.md" in u2
    assert "must never be touched. **The only exception**" in u2
    for section in (u2, u3, u4, u5):
        assert "`CLAUDE.md (headings sentence)`" in section
    assert "english-headings-sentence.sh patch CLAUDE.md > CLAUDE.md.patched" in u4
    assert "the only exception to leaving the project block untouched" in u4
    assert "[y/N]" in u4[u4.index("Headings sentence on upgrade") :]
