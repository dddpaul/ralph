"""The whole .obsidian/ folder stays out of git, on init and upgrade (TASK-358).

Obsidian rewrites its settings files, so ralph-init ignores the folder. A fresh
clone then lacks it, and ``docs_rules=on`` in .claude/task-reviewer.conf marks
the project as Documentation / Mixed instead. ``scripts/docs-project.sh`` holds
the detection and the two appends; Step 3.9 and the U2/U4/U5 text that call it
are pinned here.
"""

from __future__ import annotations

import re
import shutil
import subprocess
from pathlib import Path

import pytest
from devcontainer_config import REPO_ROOT

SKILL_DIR = REPO_ROOT / "plugins/ralph/skills/ralph-init"
INIT_MD = SKILL_DIR / "SKILL.md"
SCRIPT = SKILL_DIR / "scripts/docs-project.sh"
STEP_TITLE = "**Obsidian folder on upgrade:**"
LABEL = "skipped (append-only; obsidian lines appended)"
OLD_BLOCK = ".obsidian/workspace.json\n.obsidian/plugins/\n"


def section(start: str, end: str) -> str:
    """The SKILL.md text from ``start`` up to the next ``end`` after it."""
    text = INIT_MD.read_text("utf-8")
    first = text.index(start)
    return text[first : text.index(end, first)]


def init_block() -> str:
    """The Step 3.9 .gitignore block, exactly as written."""
    body = section("### 3.9 `.obsidian/` config", "### 3.10")
    match = re.search(r"^```\n(# Obsidian.*?)^```", body, re.DOTALL | re.MULTILINE)
    assert match, "Step 3.9 lost its Obsidian .gitignore block"
    return match.group(1)


def upgrade_step() -> str:
    """The U4 step that handles the Obsidian folder."""
    return section(STEP_TITLE, "### U4.5")


def git(root: Path, *args: str) -> str:
    """Run git in ``root`` and return its stdout."""
    identity = ["-c", "user.name=t", "-c", "user.email=t@example.com"]
    return subprocess.run(
        ["git", "-C", str(root), *identity, *args],
        capture_output=True,
        text=True,
        check=True,
    ).stdout


def run(mode: str, root: Path) -> subprocess.CompletedProcess[str]:
    """Run docs-project.sh."""
    return subprocess.run(
        ["bash", str(SCRIPT), mode, str(root)],
        capture_output=True,
        text=True,
        check=False,
    )


def write_conf(root: Path, text: str) -> Path:
    """Write .claude/task-reviewer.conf."""
    conf = root / ".claude/task-reviewer.conf"
    conf.parent.mkdir(exist_ok=True)
    conf.write_text(text)
    return conf


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    """An empty git repository."""
    root = tmp_path / "project"
    root.mkdir()
    git(root, "init", "-q")
    return root


@pytest.fixture
def vault(repo: Path) -> Path:
    """A repository with the three files init writes."""
    shutil.copytree(SKILL_DIR / "templates/obsidian", repo / ".obsidian")
    return repo


def test_init_block_is_one_ignore_line_and_hides_the_shipped_files(vault: Path) -> None:
    lines = [ln for ln in init_block().splitlines() if not ln.startswith("#")]
    assert lines == [".obsidian/"]
    for name in ["app.json", "hotkeys.json", "snippets/wide-tables.css"]:
        assert (vault / ".obsidian" / name).is_file()
    assert ".obsidian" in git(vault, "status", "--porcelain")
    (vault / ".gitignore").write_text(init_block())
    assert git(vault, "status", "--porcelain") == "?? .gitignore\n"


def test_apply_writes_the_documented_block_and_the_setting(vault: Path) -> None:
    assert run("apply", vault).returncode == 0
    assert (vault / ".gitignore").read_text() == init_block()
    assert (vault / ".claude/task-reviewer.conf").read_text() == "docs_rules=on\n"


def test_apply_keeps_other_lines_and_is_idempotent(vault: Path) -> None:
    ignore = vault / ".gitignore"
    ignore.write_text(OLD_BLOCK + "build/")
    conf = write_conf(vault, "# ours\ninfra_rules=off")
    assert run("check", vault).returncode == 1
    run("apply", vault)
    assert ignore.read_text() == OLD_BLOCK + "build/\n" + init_block()
    assert conf.read_text() == "# ours\ninfra_rules=off\ndocs_rules=on\n"
    before = (ignore.read_bytes(), conf.read_bytes())
    again = run("apply", vault)
    assert (again.returncode, again.stdout) == (0, "")
    assert (ignore.read_bytes(), conf.read_bytes()) == before
    assert (run("check", vault).returncode, run("check", vault).stdout) == (0, "")


@pytest.mark.parametrize("line", ["docs_rules=off", " docs_rules = on "])
def test_apply_keeps_an_explicit_setting(vault: Path, line: str) -> None:
    conf = write_conf(vault, f"{line}\n")
    run("apply", vault)
    assert conf.read_text() == f"{line}\n"


@pytest.mark.parametrize(
    "line", [".obsidian", "/.obsidian/", "**/.obsidian/", ".obsidian/*"]
)
def test_apply_accepts_an_existing_whole_folder_line(vault: Path, line: str) -> None:
    (vault / ".gitignore").write_text(f"{line}\n")
    run("apply", vault)
    assert (vault / ".gitignore").read_text() == f"{line}\n"


def test_apply_makes_an_ignored_conf_trackable_once(vault: Path) -> None:
    ignore = vault / ".gitignore"
    ignore.write_text(".claude/*\n.obsidian/\n")
    run("apply", vault)
    run("apply", vault)
    assert ignore.read_text() == (
        ".claude/*\n.obsidian/\n!.claude/task-reviewer.conf\n"
    )
    assert "task-reviewer.conf" in git(vault, "status", "--porcelain", "-uall")


@pytest.mark.parametrize(
    "lines", [".claude/\n", "!.claude/task-reviewer.conf\n.claude/*\n"]
)
def test_a_conf_that_stays_ignored_is_reported_every_time(
    vault: Path, lines: str
) -> None:
    ignore = vault / ".gitignore"
    ignore.write_text(lines)
    assert "still ignored" in run("apply", vault).stderr
    before = ignore.read_text()
    assert "still ignored" in run("apply", vault).stderr
    assert ignore.read_text() == before
    pending = run("check", vault)
    assert pending.returncode == 1
    assert "task-reviewer.conf is ignored" in pending.stdout


@pytest.mark.parametrize(
    ("conf", "folder", "expected"),
    [
        (None, False, 1),
        (None, True, 0),
        ("docs_rules=on\n", False, 0),
        ("docs_rules=off\ndocs_rules=on\n", False, 0),
        ("docs_rules=on\ndocs_rules=off\n", False, 1),
        ("docs_rules=off\n", True, 0),
    ],
)
def test_detect(repo: Path, conf: str | None, folder: bool, expected: int) -> None:
    if conf is not None:
        write_conf(repo, conf)
    if folder:
        (repo / ".obsidian").mkdir()
    assert run("detect", repo).returncode == expected


def test_a_code_project_is_left_alone(repo: Path) -> None:
    assert (run("check", repo).returncode, run("check", repo).stdout) == (0, "")
    run("apply", repo)
    assert sorted(p.name for p in repo.iterdir()) == [".git"]


def test_tracked_files_stay_pending_until_untracked(vault: Path) -> None:
    git(vault, "add", ".")
    git(vault, "commit", "-qm", "init")
    run("apply", vault)
    pending = run("check", vault)
    assert (pending.returncode, pending.stdout) == (
        1,
        ".obsidian/: tracked by git\n",
    )
    git(vault, "rm", "-rq", "--cached", ".obsidian")
    assert (vault / ".obsidian/app.json").is_file()
    assert run("check", vault).returncode == 0


def test_usage_and_unreadable_directory_exit_2(tmp_path: Path) -> None:
    assert run("frob", tmp_path).returncode == 2
    assert run("check", tmp_path / "absent").returncode == 2


def test_init_step_runs_the_script() -> None:
    body = section("### 3.9 `.obsidian/` config", "### 3.10")
    assert "scripts/docs-project.sh apply ." in body


def test_every_upgrade_docs_gate_uses_the_detection() -> None:
    upgrade = INIT_MD.read_text("utf-8").split("## Upgrade Mode", 1)[1]
    assert "scripts/docs-project.sh detect ." in upgrade.split("### U1:", 1)[0]
    assert "existing `.obsidian/` directory" not in upgrade
    gates = [
        "**if the project is Documentation or Mixed** (",
        "(pptx rules, Documentation / Mixed only: ",
        "One read-only check, Documentation / Mixed only (",
    ]
    for gate in gates:
        assert f"{gate}`docs-project.sh detect .` exits 0)" in upgrade


def test_u2_and_u3_make_the_step_reachable_when_all_else_is_current() -> None:
    row = "`.obsidian/ (local settings)`"
    u2 = section("### U2:", "### U3:")
    assert "scripts/docs-project.sh check ." in u2
    assert row in u2
    u3 = section("### U3:", "### U4:")
    assert f"- **{row}** when U2 added the row" in u3
    assert f"or {row} row, which are pending work" in u3


def test_upgrade_step_lists_warns_then_asks_with_no_as_default() -> None:
    step = upgrade_step()
    order = [
        "scripts/docs-project.sh apply .",
        "`git ls-files .obsidian`",
        "`git branch --list 'task-*'`",
        "**Warn before asking.**",
        "[y/N]",
        "On **y**: run `git rm -r --cached .obsidian`",
    ]
    positions = [step.index(part) for part in order]
    assert positions == sorted(positions)
    assert "On **N** (default) or an empty answer: leave the index alone" in step
    warning = step[positions[3] : positions[4]]
    for part in [
        "overwrites",
        "deletes them",
        "Every other clone",
        "copy `.obsidian/`",
    ]:
        assert part in warning


@pytest.mark.parametrize("staged", [True, False])
def test_the_advice_for_other_clones_unblocks_the_pull(
    vault: Path, tmp_path: Path, staged: bool
) -> None:
    git(vault, "add", ".")
    git(vault, "commit", "-qm", "track the folder")
    clone = tmp_path / "clone"
    git(tmp_path, "clone", "-q", str(vault), str(clone))
    git(vault, "rm", "-rq", "--cached", ".obsidian")
    git(vault, "commit", "-qm", "untrack the folder")
    (clone / ".obsidian/app.json").write_text("{}\n")
    if staged:
        git(clone, "add", ".obsidian")

    with pytest.raises(subprocess.CalledProcessError):
        git(clone, "pull", "-q", "--ff-only")
    match = re.search(r"discard those changes with `git ([^`]+)`", upgrade_step())
    assert match, "the upgrade step lost its advice for other clones"
    git(clone, *match.group(1).split())
    git(clone, "pull", "-q", "--ff-only")

    assert git(clone, "ls-files", ".obsidian") == ""


def test_u5_lists_the_labels() -> None:
    assert f"`{LABEL}`" in upgrade_step()
    labels = section("Use these labels:", "\n\n")
    assert f"**{LABEL}**" in labels
    assert "**`.obsidian/ (local settings)`**" in labels
