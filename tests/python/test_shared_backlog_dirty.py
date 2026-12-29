"""What the shared-backlog script says when uncommitted changes stop it (TASK-359).

``sync``, ``claim``, ``release``, ``integrate`` and ``renumber`` refuse while a
tracked file has uncommitted changes. The refusal lists the changed files, marks
those whose changes are whitespace only, and changes nothing in the clone.
"""

from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path

import pytest
from devcontainer_config import REPO_ROOT

SCRIPT = REPO_ROOT / "plugins/ralph/scripts/shared-backlog.sh"
BASH = shutil.which("bash") or "/bin/bash"
TABLE = "| a | b |\n|---|---|\n| cell | x |\n"
ALIGNED = "| a    | b   |\n|---|---|\n| cell | x   |\n"
MARK = " (whitespace only)"
CYRILLIC = "Заметка о слоях.md"
COMMIT_OR_STASH = "commit or stash them first"


@pytest.fixture
def env(tmp_path: Path) -> dict[str, str]:
    """An environment isolated from the host's git config and holder."""
    home = tmp_path / "home"
    home.mkdir()
    dropped = ("GIT_", "SHARED_BACKLOG_", "RALPH_")
    out = {k: v for k, v in os.environ.items() if not k.startswith(dropped)}
    out.update(HOME=str(home), GIT_CONFIG_NOSYSTEM="1")
    for key, value in (("user.name", "tester"), ("user.email", "t@example.invalid")):
        subprocess.run(["git", "config", "--global", key, value], env=out, check=True)
    return out


class Clone:
    """A clone of a scratch origin, with the script run in it."""

    def __init__(self, root: Path, env: dict[str, str]) -> None:
        self.root = root
        self.env = env

    def git(self, *args: str) -> str:
        """Run git in the clone and return its stdout."""
        return subprocess.run(
            ["git", *args],
            cwd=self.root,
            env=self.env,
            check=True,
            capture_output=True,
            text=True,
        ).stdout

    def write(self, name: str, text: str) -> None:
        """Write ``text`` to the file ``name``."""
        (self.root / name).write_text(text, encoding="utf-8")

    def commit(self, files: dict[str, str]) -> None:
        """Commit ``files`` and push them to origin."""
        for name, text in files.items():
            self.write(name, text)
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "files")
        self.git("push", "-q", "origin", "master")

    def refuse(self, *args: str, cwd: Path | None = None) -> list[str]:
        """Run the script, check that it refuses, and return its stderr lines."""
        result = subprocess.run(
            [BASH, str(SCRIPT), *args],
            cwd=cwd or self.root,
            env=self.env,
            capture_output=True,
            check=False,
            stdin=subprocess.DEVNULL,
            timeout=60,
        )
        stderr = result.stderr.decode("utf-8")
        assert result.returncode == 1, stderr
        assert result.stdout == b""
        return stderr.splitlines()

    def listed(self) -> list[str]:
        """Return the file lines of a refused ``sync``, without the indent."""
        first, *rest = self.refuse("sync")
        assert first == refusal(COMMIT_OR_STASH)
        assert all(line.startswith("  ") for line in rest)
        return [line[2:] for line in rest]


def refusal(advice: str) -> str:
    """Return the first line of the refusal."""
    return f"shared-backlog: working tree has uncommitted changes; {advice}:"


@pytest.fixture
def clone(tmp_path: Path, env: dict[str, str]) -> Clone:
    """A clean clone on master, level with its origin."""
    origin = tmp_path / "origin.git"
    root = tmp_path / "clone"
    for args in (
        ["init", "-q", "--bare", "-b", "master", str(origin)],
        ["init", "-q", "-b", "master", str(root)],
    ):
        subprocess.run(["git", *args], env=env, check=True)
    out = Clone(root, env)
    out.git("remote", "add", "origin", str(origin))
    out.commit({"table.md": TABLE, "text.md": "one\n", "sub.md": "s\n"})
    return out


@pytest.mark.parametrize(
    ("args", "advice"),
    [
        (("sync",), COMMIT_OR_STASH),
        (("claim", "1", "--as", "@host-a"), COMMIT_OR_STASH),
        (("release", "1", "--as", "@host-a"), COMMIT_OR_STASH),
        (("integrate",), COMMIT_OR_STASH),
        (("renumber",), "commit them first"),
    ],
    ids=lambda value: value[0] if isinstance(value, tuple) else None,
)
def test_command_refuses_lists_files_and_changes_nothing(
    clone: Clone, args: tuple[str, ...], advice: str
) -> None:
    """Every command that needs a clean tree names the files and leaves them alone."""
    clone.write("sub.md", "stashed\n")
    clone.git("stash", "-q")
    clone.write("table.md", ALIGNED)
    clone.write("text.md", "two\n")
    clone.git("add", "text.md")
    clone.write("untracked.md", "u\n")

    def state() -> tuple[str, ...]:
        return (
            clone.git("status", "--porcelain"),
            clone.git("stash", "list"),
            clone.git("rev-parse", "HEAD"),
            clone.git("diff", "HEAD"),
            clone.git("diff", "--cached"),
        )

    before = state()
    assert clone.refuse(*args) == [
        refusal(advice),
        f"  table.md{MARK}",
        "  text.md",
    ]
    assert state() == before


def test_only_whitespace_changes_are_marked(clone: Clone) -> None:
    """Text, mode, added, deleted, renamed and binary changes carry no mark."""
    clone.commit(
        {
            "binary.bin": "a\0b\n",
            "deleted.md": "d\n",
            "mode.md": "m\n",
            "mode-and-space.md": "m n\n",
            "old name.md": "a long enough line to detect the rename\n",
            "staged-space.md": "a b\n",
        }
    )
    clone.write("table.md", ALIGNED)
    clone.write("text.md", "one  two\n")
    clone.write("binary.bin", "a\0 b\n")
    (clone.root / "deleted.md").unlink()
    (clone.root / "mode.md").chmod(0o755)
    clone.write("mode-and-space.md", "m  n\n")
    (clone.root / "mode-and-space.md").chmod(0o755)
    clone.git("mv", "old name.md", "new name.md")
    clone.write("staged-space.md", "a  b\n")
    clone.write("added.md", "  \n")
    clone.git("add", "staged-space.md", "added.md")
    assert sorted(clone.listed()) == sorted(
        [
            "added.md",
            "binary.bin",
            "deleted.md",
            "mode-and-space.md",
            "mode.md",
            "old name.md -> new name.md",
            f"staged-space.md{MARK}",
            f"table.md{MARK}",
            "text.md",
        ]
    )


@pytest.mark.parametrize("working_tree", ["one\n", "one \n"])
def test_staged_text_change_is_not_marked(clone: Clone, working_tree: str) -> None:
    """A staged text change is listed unmarked whatever the working tree holds."""
    clone.write("text.md", "two\n")
    clone.git("add", "text.md")
    clone.write("text.md", working_tree)
    assert clone.listed() == ["text.md"]


def test_names_are_readable(clone: Clone) -> None:
    """Spaces, Cyrillic letters and glob characters print as they are."""
    names = [CYRILLIC, "a [b] *.md", ":(top) x.md"]
    clone.commit(dict.fromkeys(names, TABLE))
    for name in names:
        clone.write(name, ALIGNED)
    assert sorted(clone.listed()) == sorted(f"{name}{MARK}" for name in names)


def test_a_control_character_does_not_break_the_line(clone: Clone) -> None:
    """A newline in a name cannot forge a second entry."""
    clone.commit({"a\nb.md": "x\n"})
    clone.write("a\nb.md", "y\n")
    assert clone.listed() == ["a?b.md"]


def test_user_diff_settings_do_not_change_the_mark(clone: Clone) -> None:
    """Forced colour and an external diff tool leave the mark correct."""
    clone.git("config", "color.ui", "always")
    clone.git("config", "diff.external", "true")
    clone.write("table.md", ALIGNED)
    clone.write("text.md", "two\n")
    assert clone.listed() == [f"table.md{MARK}", "text.md"]


def test_works_from_a_subdirectory(clone: Clone) -> None:
    """The mark does not depend on the caller's directory."""
    (clone.root / "notes").mkdir()
    clone.write("table.md", ALIGNED)
    lines = clone.refuse("sync", cwd=clone.root / "notes")
    assert lines[1:] == [f"  table.md{MARK}"]


@pytest.mark.parametrize(("count", "rest"), [(20, []), (23, ["... and 3 more"])])
def test_list_stops_at_twenty(clone: Clone, count: int, rest: list[str]) -> None:
    """At most 20 files are listed; the number of the rest follows."""
    names = [f"n{i:02}.md" for i in range(count)]
    clone.commit(dict.fromkeys(names, "x\n"))
    for name in names:
        clone.write(name, "y\n")
    assert clone.listed() == names[:20] + rest
