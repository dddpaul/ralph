"""The devcontainer backlog.md pin and upgrade's in-place patch for a bare one (TASK-349).

The npm step used to install ``backlog.md`` with no version. Docker caches the
layer, so the version only moved when the step re-ran — and then to whatever npm
had, such as a 2.0.0 Ralph does not support. ``Dockerfile.base`` now pins it
like Claude Code: a default-less ``ARG BACKLOG_MD_VERSION`` next to
``ARG CLAUDE_CODE_VERSION``, a ``LABEL``, an ``X.Y.Z`` guard and a
``backlog --version`` check. ``ralph upgrade`` never re-assembles
``.devcontainer/Dockerfile``, so ``scripts/unpinned-backlog.sh`` finds a bare
install (``check``) and prints the file with the pin (``patch``); SKILL.md writes
it only on a yes.

Every fresh assembly is also put through all six upgrade detectors.
"""

from __future__ import annotations

import os
import re
import shutil
import subprocess
from pathlib import Path

import pytest
from devcontainer_config import (
    BOTH,
    BOTH_IDS,
    LIVE_DIR,
    REPO_ROOT,
    TEMPLATE_DIR,
    load_jsonc,
)

SKILL_DIR = REPO_ROOT / "plugins/ralph/skills/ralph-init"
SCRIPTS = SKILL_DIR / "scripts"
SCRIPT = SCRIPTS / "unpinned-backlog.sh"
SKILL_MD = SKILL_DIR / "SKILL.md"
LANG_DIR = TEMPLATE_DIR / "lang"
BASE = (TEMPLATE_DIR / "Dockerfile.base").read_text("utf-8")
PIN = "1.57.4"
FLAVOURS = ("node", "python", "go", "docs")
DETECTORS = (
    "outdated-node-base.sh",
    "stale-runtime-copy.sh",
    "floating-uv-copy.sh",
    "early-claude-arg.sh",
    "broad-sudoers-chown.sh",
    "unpinned-backlog.sh",
)
# The template before TASK-349: a bare backlog.md in the npm step.
PRE_349_REV = "b862ffb"
BASE_PATH = "plugins/ralph/skills/ralph-init/templates/devcontainer/Dockerfile.base"
BLOCK = """\
ARG CLAUDE_CODE_VERSION
ARG BACKLOG_MD_VERSION
LABEL dev.ralph.claude-code-version="${CLAUDE_CODE_VERSION}"
LABEL dev.ralph.backlog-md-version="${BACKLOG_MD_VERSION}"
RUN { echo "${CLAUDE_CODE_VERSION}" | grep -Eqx '[0-9]+\\.[0-9]+\\.[0-9]+' \\
    || { echo "CLAUDE_CODE_VERSION must be a concrete X.Y.Z, got '${CLAUDE_CODE_VERSION}'" >&2; exit 1; }; } \\
  && { echo "${BACKLOG_MD_VERSION}" | grep -Eqx '[0-9]+\\.[0-9]+\\.[0-9]+' \\
    || { echo "BACKLOG_MD_VERSION must be a concrete X.Y.Z, got '${BACKLOG_MD_VERSION}'" >&2; exit 1; }; } \\
  && npm install -g @anthropic-ai/claude-code@${CLAUDE_CODE_VERSION} backlog.md@${BACKLOG_MD_VERSION} \\
  && claude --version | grep -qF "${CLAUDE_CODE_VERSION}" \\
  && backlog --version | grep -qxF "${BACKLOG_MD_VERSION}"
"""
GUARD = """\
{ echo "${BACKLOG_MD_VERSION}" | grep -Eqx '[0-9]+\\.[0-9]+\\.[0-9]+' \\
    || { echo "BACKLOG_MD_VERSION must be a concrete X.Y.Z, got '${BACKLOG_MD_VERSION}'" >&2; exit 1; }; }"""
ARG_LABEL = 'ARG BACKLOG_MD_VERSION\nLABEL dev.ralph.backlog-md-version="${BACKLOG_MD_VERSION}"\n'
CHECK = '  && backlog --version | grep -qxF "${BACKLOG_MD_VERSION}"\n'


def unpin(text: str) -> str:
    """``text`` with the backlog.md pin taken out again: the pre-TASK-349 layout."""
    for old, new in (
        (ARG_LABEL.split("\n")[0] + "\n", ""),
        (ARG_LABEL.split("\n")[1] + "\n", ""),
        ("  && " + GUARD + " \\\n", ""),
        ("backlog.md@${BACKLOG_MD_VERSION}", "backlog.md"),
        (" \\\n" + CHECK, "\n"),
    ):
        assert text.count(old) == 1, old
        text = text.replace(old, new)
    return text


def assemble(flavour: str, base: str = BASE) -> str:
    """Assemble ``base`` for ``flavour`` the way ralph-init Step 3.6 does."""
    return base.replace(
        "{{LANGUAGE_STAGE}}",
        (LANG_DIR / f"Dockerfile.lang.{flavour}").read_text("utf-8"),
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


def write(tmp_path: Path, text: str, name: str = "Dockerfile") -> Path:
    path = tmp_path / name
    path.write_bytes(text.encode("utf-8"))
    return path


def pre_349_base() -> str:
    result = subprocess.run(
        ["git", "-C", str(REPO_ROOT), "show", f"{PRE_349_REV}:{BASE_PATH}"],
        capture_output=True,
        text=True,
        check=False,
    )
    if result.returncode != 0:
        pytest.skip(f"{PRE_349_REV} not in this clone: {result.stderr.strip()}")
    return result.stdout


@pytest.mark.parametrize(
    "path",
    (TEMPLATE_DIR / "Dockerfile.base", LIVE_DIR / "Dockerfile"),
    ids=("template", "live"),
)
def test_dockerfile_carries_the_pinned_block(path: Path) -> None:
    text = path.read_text("utf-8")
    assert BLOCK in text
    assert re.findall(r"^ARG BACKLOG_MD_VERSION.*$", text, flags=re.MULTILINE) == [
        "ARG BACKLOG_MD_VERSION"
    ]


@pytest.mark.parametrize("path", BOTH, ids=BOTH_IDS)
def test_build_arg_pins_backlog(path: Path) -> None:
    args = load_jsonc(path)["build"]["args"]
    assert args["BACKLOG_MD_VERSION"] == PIN
    keys = list(args)
    assert keys.index("BACKLOG_MD_VERSION") == keys.index("CLAUDE_CODE_VERSION") + 1


@pytest.mark.parametrize(
    ("value", "ok"),
    [
        (PIN, True),
        ("latest", False),
        ("", False),
        ("2.0.0-rc.1", False),
        ("1.57", False),
    ],
)
def test_guard_rejects_a_non_concrete_version(value: str, ok: bool) -> None:
    result = subprocess.run(
        ["sh", "-c", GUARD],
        env={"BACKLOG_MD_VERSION": value, "PATH": "/usr/bin:/bin"},
        capture_output=True,
        text=True,
        check=False,
    )
    assert (result.returncode == 0) is ok, result.stderr


def test_version_check_matches_the_cli_output_format() -> None:
    # `backlog --version` prints the bare version, which grep -x needs.
    backlog = shutil.which("backlog")
    if backlog is None:
        pytest.skip("backlog not installed")
    out = subprocess.run(
        [backlog, "--version"], capture_output=True, text=True, check=True
    )
    assert re.fullmatch(r"\d+\.\d+\.\d+\n", out.stdout), out.stdout


def test_unpin_gives_the_pre_349_template() -> None:
    assert unpin(BASE) == pre_349_base()


@pytest.mark.parametrize("detector", DETECTORS)
@pytest.mark.parametrize("flavour", FLAVOURS)
def test_fresh_assembly_passes_every_detector(
    tmp_path: Path, flavour: str, detector: str
) -> None:
    out = run("check", write(tmp_path, assemble(flavour)), SCRIPTS / detector)
    assert (out.returncode, out.stdout) == (0, ""), out.stderr


@pytest.mark.parametrize("flavour", FLAVOURS)
def test_pre_349_dockerfile_is_flagged_and_patched(
    tmp_path: Path, flavour: str
) -> None:
    old = assemble(flavour, pre_349_base())
    path = write(tmp_path, old)
    check = run("check", path)
    assert check.returncode == 1, check.stderr
    (line,) = check.stdout.splitlines()
    assert "backlog.md" in line
    out = run("patch", path)
    assert out.returncode == 0, out.stderr
    # The patch reproduces the fresh assembly byte for byte.
    assert out.stdout == assemble(flavour)
    # Confirm-only: the script prints, SKILL.md writes on a yes.
    assert path.read_text("utf-8") == old
    patched = write(tmp_path, out.stdout, "Dockerfile.patched")
    for detector in DETECTORS:
        assert run("check", patched, SCRIPTS / detector).returncode == 0, detector


def test_patch_of_a_single_line_run_puts_the_pin_above_it(tmp_path: Path) -> None:
    old = (
        "FROM node:24-bookworm\n"
        "ARG CLAUDE_CODE_VERSION=latest\n"
        "RUN echo first\n"
        "RUN npm install -g @anthropic-ai/claude-code@${CLAUDE_CODE_VERSION} backlog.md\n"
        "RUN echo after\n"
    )
    out = run("patch", write(tmp_path, old))
    assert out.returncode == 0, out.stderr
    assert out.stdout == (
        "FROM node:24-bookworm\n"
        "ARG CLAUDE_CODE_VERSION=latest\n"
        "RUN echo first\n" + ARG_LABEL + "RUN " + GUARD + " \\\n"
        "  && npm install -g @anthropic-ai/claude-code@${CLAUDE_CODE_VERSION} "
        "backlog.md@${BACKLOG_MD_VERSION} \\\n" + CHECK + "RUN echo after\n"
    )
    assert run("check", write(tmp_path, out.stdout, "p")).returncode == 0


def test_patch_keeps_crlf_line_endings(tmp_path: Path) -> None:
    old = assemble("node", pre_349_base()).replace("\n", "\r\n")
    out = subprocess.run(
        ["bash", str(SCRIPT), "patch", str(write(tmp_path, old))],
        capture_output=True,
        check=False,
    )
    assert out.returncode == 0, out.stderr
    assert out.stdout.decode("utf-8") == assemble("node").replace("\n", "\r\n")


@pytest.mark.parametrize(
    "npm",
    [
        "backlog.md@1.57.4",
        "backlog.md@${BACKLOG_MD_VERSION}",
        "backlog.md@$BACKLOG_MD_VERSION",
        "other-backlog.md",
    ],
)
def test_pinned_install_is_left_alone(tmp_path: Path, npm: str) -> None:
    path = write(tmp_path, f"FROM node:24\nRUN npm install -g {npm}\n")
    check = run("check", path)
    assert (check.returncode, check.stdout) == (0, "")
    out = run("patch", path)
    assert (out.returncode, out.stdout) == (1, "")


def test_earlier_stage_is_not_the_devcontainer(tmp_path: Path) -> None:
    path = write(
        tmp_path, "FROM node:24 AS tools\nRUN npm i -g backlog.md\nFROM node:24\n"
    )
    assert run("check", path).returncode == 0


@pytest.mark.parametrize(
    ("text", "why"),
    [
        ("FROM n\nRUN npm install -g backlog.md@latest\n", "is a tag"),
        (
            "FROM n\nRUN npm i -g backlog.md\nRUN npm i -g backlog.md\n",
            "more than once",
        ),
        ("FROM n\nRUN npm i -g backlog.md backlog.md@1.0.0\n", "more than once"),
        (
            "FROM n\nARG BACKLOG_MD_VERSION=1.0.0\nRUN npm i -g backlog.md\n",
            "already declared",
        ),
        ("FROM n\nRUN set -e; \\\n    npm i -g backlog.md\n", "does not continue"),
    ],
    ids=("tag", "two-runs", "two-tokens", "arg-exists", "no-and"),
)
def test_patch_refuses(tmp_path: Path, text: str, why: str) -> None:
    path = write(tmp_path, text)
    assert run("check", path).returncode == 1
    out = run("patch", path)
    assert (out.returncode, out.stdout) == (3, ""), out.stderr
    assert why in out.stderr and "patch by hand" in out.stderr


@pytest.mark.parametrize(
    "args", [[], ["check"], ["fix", "Dockerfile"], ["check", "/nonexistent"]]
)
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
    old = assemble("docs", pre_349_base())
    path = write(tmp_path, old)
    assert run("check", path, env=env).returncode == 1
    out = run("patch", path, env=env)
    assert (out.returncode, out.stdout) == (0, assemble("docs")), out.stderr


def _upgrade_section() -> str:
    text = SKILL_MD.read_text("utf-8")
    return text[text.index("## Upgrade Mode") :]


def test_skill_md_documents_the_pin_in_init() -> None:
    text = SKILL_MD.read_text("utf-8")
    init = text[: text.index("## Upgrade Mode")]
    assert "**backlog.md version pin" in init
    assert "grep '\"BACKLOG_MD_VERSION\"' .devcontainer/devcontainer.json" in init
    assert "dev.ralph.backlog-md-version" in init


def test_skill_md_runs_the_detector_on_upgrade() -> None:
    upgrade = _upgrade_section()
    u2 = upgrade[upgrade.index("### U2") : upgrade.index("### U3")]
    u3 = upgrade[upgrade.index("### U3") : upgrade.index("### U4")]
    u4 = upgrade[upgrade.index("### U4") : upgrade.index("### U5")]
    u5 = upgrade[upgrade.index("### U5") :]
    assert "unpinned-backlog.sh check .devcontainer/Dockerfile" in u2
    assert "skipped (assembled; unpinned backlog)" in u2
    assert "outdated node base; unpinned backlog" in u2
    assert "`unpinned backlog`" in u3
    assert "unpinned-backlog.sh patch .devcontainer/Dockerfile" in u4
    assert "never-downgrade rule" in u4 and "`BACKLOG_MD_VERSION`" in u4
    for label in (
        "backlog pinned",
        "unpinned backlog, user declined",
        "unpinned backlog, patch by hand",
    ):
        assert label in u4, label
        assert label in u5, label
    assert "sudoers, node base, backlog" in u5


def test_skill_md_version_pin_patch_leaves_backlog_to_its_own_offer() -> None:
    # The Claude Code version-pin patch must not write ${BACKLOG_MD_VERSION}
    # without its ARG: the stage would see an empty value and fail every build.
    # It writes the pre-349 npm RUN, which the backlog offer then pins (the
    # pre-349 patch test above shows that result equals a fresh assembly).
    u4 = _upgrade_section()
    u4 = u4[u4.index("### U4") : u4.index("### U5")]
    pin = u4[u4.index("**Claude Code version pin on upgrade:**") : u4.index("Whenever the pin changed")]
    assert "This patch leaves backlog.md alone" in pin
    assert "write no `ARG BACKLOG_MD_VERSION`" in pin
    assert "also carries the backlog.md pin" not in u4
    offer = u4[u4.index("**Unpinned backlog.md on upgrade:**") :]
    offer = offer[: offer.index("All seven Dockerfile outcomes")]
    assert "If the version-pin patch above was accepted in this run" not in offer
    assert "this offer is the only place the backlog.md pin is written on upgrade" in offer
    steps = re.findall(r"^(\d+)\. ", offer, flags=re.MULTILINE)
    assert steps == ["1", "2", "3", "4", "5"]
