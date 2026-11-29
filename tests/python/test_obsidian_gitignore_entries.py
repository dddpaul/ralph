"""Obsidian per-machine files stay out of git, on init and on upgrade (TASK-346).

Obsidian writes .obsidian/appearance.json and .obsidian/core-plugins.json per
machine. Step 3.9 of ralph-init appends them to .gitignore with the other
vault-local state. Upgrade never diffs .gitignore (U2 skips it as append-only),
so a line reaches an existing project only through an explicit U4 step; the
step and its U5 label are pinned here.
"""

from __future__ import annotations

import re

from devcontainer_config import REPO_ROOT

INIT_MD = REPO_ROOT / "plugins/ralph/skills/ralph-init/SKILL.md"
NEW_ENTRIES = [".obsidian/appearance.json", ".obsidian/core-plugins.json"]
STEP_TITLE = "**Obsidian per-machine settings on upgrade:**"
LABEL = "skipped (append-only; obsidian settings appended)"


def section(start: str, end: str) -> str:
    """The SKILL.md text from ``start`` up to the next ``end`` after it."""
    text = INIT_MD.read_text("utf-8")
    first = text.index(start)
    return text[first : text.index(end, first)]


def init_block_lines() -> list[str]:
    """The lines of the Step 3.9 .gitignore block, exactly as written."""
    body = section("### 3.9 `.obsidian/` config", "### 3.10")
    match = re.search(r"^```\n(# Obsidian.*?)^```", body, re.DOTALL | re.MULTILINE)
    assert match, "Step 3.9 lost its Obsidian .gitignore block"
    return match.group(1).splitlines()


def upgrade_step() -> str:
    """The U4 paragraph that appends the Obsidian entries."""
    body = section("### U4: Apply Updates", "### U4.5")
    return next(p for p in body.split("\n\n") if p.startswith(STEP_TITLE))


def test_init_block_ignores_the_per_machine_settings() -> None:
    lines = init_block_lines()
    for entry in NEW_ENTRIES:
        assert lines.count(entry) == 1


def test_init_block_keeps_the_vault_local_state() -> None:
    lines = init_block_lines()
    for entry in [
        ".obsidian/workspace.json",
        ".obsidian/workspace-mobile.json",
        ".obsidian/plugins/",
        ".obsidian/community-plugins.json",
    ]:
        assert entry in lines


def test_init_block_does_not_ignore_the_shipped_config() -> None:
    joined = "\n".join(init_block_lines())
    for shipped in ["app.json", "hotkeys.json", "snippets/"]:
        assert shipped not in joined


def test_upgrade_appends_each_absent_entry_once_when_the_vault_exists() -> None:
    step = upgrade_step()
    for entry in NEW_ENTRIES:
        assert f"`{entry}`" in step
    assert "`.obsidian/` directory" in step
    assert "that is absent" in step
    assert "never a duplicate" in step
    assert "`.gitignore`" in step


def test_upgrade_step_names_its_u5_label() -> None:
    assert f"`{LABEL}`" in upgrade_step()


def test_u5_lists_the_label() -> None:
    labels = section("Use these labels:", "\n\n")
    assert f"**{LABEL}**" in labels
