"""The devcontainer Node base and upgrade's in-place patch for an old one (TASK-347).

The pinned Claude Code declares ``engines.node >=22.0.0``, so TASK-347 moved
``Dockerfile.base`` from ``FROM node:20`` to ``FROM node:24-bookworm``, naming
the Debian suite so it does not move under projects. ``ralph upgrade`` never
re-assembles ``.devcontainer/Dockerfile``, so older projects keep ``node:20``.
``scripts/outdated-node-base.sh`` finds it (``check``) and prints the file with
the shipped base in its place (``patch``); SKILL.md writes it only on a yes.

Every fresh assembly is also put through all six upgrade detectors, so the new
base cannot trip the suite rule of ``stale-runtime-copy.sh`` or any other check.
"""

from __future__ import annotations

import os
import re
import shutil
import subprocess
from pathlib import Path

import pytest
from devcontainer_config import REPO_ROOT, TEMPLATE_DIR

SKILL_DIR = REPO_ROOT / "plugins/ralph/skills/ralph-init"
SCRIPTS = SKILL_DIR / "scripts"
SCRIPT = SCRIPTS / "outdated-node-base.sh"
SKILL_MD = SKILL_DIR / "SKILL.md"
LANG_DIR = TEMPLATE_DIR / "lang"
BASE = (TEMPLATE_DIR / "Dockerfile.base").read_text("utf-8")
SHIPPED = "node:24-bookworm"
FLAVOURS = ("node", "python", "go", "docs")
DETECTORS = (
    "outdated-node-base.sh",
    "stale-runtime-copy.sh",
    "floating-uv-copy.sh",
    "early-claude-arg.sh",
    "broad-sudoers-chown.sh",
    "unpinned-backlog.sh",
)
# The template before TASK-347: FROM node:20.
PRE_347_REV = "4d58917"
BASE_PATH = "plugins/ralph/skills/ralph-init/templates/devcontainer/Dockerfile.base"


def assemble(flavour: str, base: str = BASE) -> str:
    """Assemble ``base`` for ``flavour`` the way ralph-init Step 3.6 does."""
    return base.replace(
        "{{LANGUAGE_STAGE}}", (LANG_DIR / f"Dockerfile.lang.{flavour}").read_text("utf-8")
    ).replace(
        "{{LANGUAGE_INSTALL}}",
        (LANG_DIR / f"Dockerfile.install.{flavour}").read_text("utf-8"),
    )


def run(
    mode: str,
    dockerfile: Path,
    script: Path = SCRIPT,
    env: dict[str, str] | None = None,
) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["bash", str(script), mode, str(dockerfile)],
        capture_output=True,
        text=True,
        check=False,
        env=env,
    )


def write(tmp_path: Path, text: str) -> Path:
    path = tmp_path / "Dockerfile"
    path.write_text(text, encoding="utf-8")
    return path


def pre_347_base() -> str:
    result = subprocess.run(
        ["git", "-C", str(REPO_ROOT), "show", f"{PRE_347_REV}:{BASE_PATH}"],
        capture_output=True,
        text=True,
        check=False,
    )
    if result.returncode != 0:
        pytest.skip(f"{PRE_347_REV} not in this clone: {result.stderr.strip()}")
    return result.stdout


def test_template_base_is_node_24_bookworm() -> None:
    froms = re.findall(r"^FROM node:.*$", BASE, flags=re.MULTILINE)
    assert froms == [f"FROM {SHIPPED}"]


@pytest.mark.parametrize("detector", DETECTORS)
@pytest.mark.parametrize("flavour", FLAVOURS)
def test_fresh_assembly_passes_every_detector(
    tmp_path: Path, flavour: str, detector: str
) -> None:
    out = run("check", write(tmp_path, assemble(flavour)), SCRIPTS / detector)
    assert (out.returncode, out.stdout) == (0, ""), out.stderr


@pytest.mark.parametrize("flavour", FLAVOURS)
def test_pre_347_dockerfile_is_flagged_and_patched(tmp_path: Path, flavour: str) -> None:
    old = assemble(flavour, pre_347_base())
    path = write(tmp_path, old)
    check = run("check", path)
    assert check.returncode == 1, check.stderr
    (line,) = check.stdout.splitlines()
    assert "node:20" in line and SHIPPED in line
    out = run("patch", path)
    assert out.returncode == 0, out.stderr
    assert out.stdout == old.replace("\nFROM node:20\n", f"\nFROM {SHIPPED}\n", 1)
    # Confirm-only: the script prints, SKILL.md writes on a yes.
    assert path.read_text("utf-8") == old
    patched = write(tmp_path, out.stdout)
    for detector in ("outdated-node-base.sh", "stale-runtime-copy.sh"):
        assert run("check", patched, SCRIPTS / detector).returncode == 0, detector


@pytest.mark.parametrize(
    ("line", "patched"),
    [
        ("FROM node:20-bookworm AS dev", f"FROM {SHIPPED} AS dev"),
        ("FROM --platform=linux/amd64 node:22", f"FROM --platform=linux/amd64 {SHIPPED}"),
        ("from\tnode:20.11.1", f"from\t{SHIPPED}"),
        ("FROM docker.io/library/node:18", f"FROM {SHIPPED}"),
    ],
)
def test_patch_keeps_flags_and_spacing(tmp_path: Path, line: str, patched: str) -> None:
    head = "FROM golang:1.25 AS golang\n"
    tail = "\nRUN echo kept\n"
    path = write(tmp_path, head + line + tail)
    assert run("check", path).returncode == 1
    out = run("patch", path)
    assert (out.returncode, out.stdout) == (0, head + patched + tail), out.stderr


@pytest.mark.parametrize("ref", ["node:20-bullseye", "node:20-slim", "node:20-alpine"])
def test_patch_refuses_another_suite_or_variant(tmp_path: Path, ref: str) -> None:
    path = write(tmp_path, f"FROM {ref}\nRUN true\n")
    assert run("check", path).returncode == 1
    out = run("patch", path)
    assert (out.returncode, out.stdout) == (3, "")
    assert ref in out.stderr and "patch by hand" in out.stderr


@pytest.mark.parametrize(
    "ref", [SHIPPED, "node:25", "node", "node:lts", "node@sha256:" + "0" * 64, "python:3.14"]
)
def test_current_or_unversioned_base_is_left_alone(tmp_path: Path, ref: str) -> None:
    path = write(tmp_path, f"FROM node:20 AS build\nFROM {ref}\n")
    check = run("check", path)
    assert (check.returncode, check.stdout) == (0, "")
    out = run("patch", path)
    assert (out.returncode, out.stdout) == (1, "")


def test_only_the_last_from_is_the_base(tmp_path: Path) -> None:
    path = write(tmp_path, f"FROM {SHIPPED}\nFROM node:20\n")
    out = run("patch", path)
    assert (out.returncode, out.stdout) == (0, f"FROM {SHIPPED}\nFROM {SHIPPED}\n")


@pytest.mark.parametrize("args", [[], ["check"], ["fix", "Dockerfile"], ["check", "/nonexistent"]])
def test_usage_and_read_errors_exit_2(args: list[str]) -> None:
    out = subprocess.run(
        ["bash", str(SCRIPT), *args], capture_output=True, text=True, check=False
    )
    assert (out.returncode, out.stdout) == (2, "")


def test_detector_runs_under_mawk(tmp_path: Path) -> None:
    mawk = shutil.which("mawk")
    if mawk is None:
        pytest.skip("mawk not installed")
    bindir = tmp_path / "bin"
    bindir.mkdir()
    (bindir / "awk").symlink_to(mawk)
    env = {**os.environ, "PATH": f"{bindir}{os.pathsep}{os.environ['PATH']}"}
    path = write(tmp_path, "FROM node:20 AS dev\n")
    assert run("check", path, env=env).returncode == 1
    out = run("patch", path, env=env)
    assert (out.returncode, out.stdout) == (0, f"FROM {SHIPPED} AS dev\n")


def _upgrade_section() -> str:
    text = SKILL_MD.read_text("utf-8")
    return text[text.index("## Upgrade Mode") :]


def test_skill_md_runs_the_detector_on_upgrade() -> None:
    upgrade = _upgrade_section()
    u2 = upgrade[upgrade.index("### U2") : upgrade.index("### U3")]
    u3 = upgrade[upgrade.index("### U3") : upgrade.index("### U4")]
    u5 = upgrade[upgrade.index("### U5") :]
    assert "outdated-node-base.sh check .devcontainer/Dockerfile" in u2
    assert "skipped (assembled; outdated node base)" in u2
    assert "`outdated node base`" in u3
    assert "outdated-node-base.sh patch .devcontainer/Dockerfile" in upgrade
    for label in (
        "node base moved",
        "outdated node base, user declined",
        "outdated node base, patch by hand",
    ):
        assert label in u5, label
    assert "sudoers, node base" in u5


def test_skill_md_ties_ebadengine_to_a_major_below_22() -> None:
    # The detector flags any major below the shipped one, but only a major
    # below 22 trips Claude Code's engines.node >=22.0.0.
    upgrade = _upgrade_section()
    u3 = upgrade[upgrade.index("### U3") : upgrade.index("### U4")]
    u4 = upgrade[upgrade.index("### U4") : upgrade.index("### U5")]
    u5 = upgrade[upgrade.index("### U5") :]
    assert "When its major is below 22" in u3
    assert "(below Node 22, npm also warns EBADENGINE)" in u4
    assert "below Node 22, Claude Code also runs on a Node it does not support" in u5
    assert "Claude Code still runs on a Node it does not support" not in upgrade
    # The by-hand fix must reach the shipped major, or U2 flags it again.
    assert "another tag of Node 24 or newer, the shipped major" in u4
    assert "Node 22+ tag" not in upgrade


def test_skill_md_no_longer_describes_node_20_as_the_template_base() -> None:
    text = SKILL_MD.read_text("utf-8")
    assert "the `node:20` (bookworm) base" not in text
    assert "over `node:20-bookworm`" not in text
    assert f"`FROM {SHIPPED}`" in text
