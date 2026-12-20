"""PreToolUse commit guards deny only real commits (TASK-281).

``commit-msg-guard.sh`` and ``commit-prefix-guard.sh`` are registered with
``if: Bash(git *)`` / ``if: Bash(gh *)`` (because ``git -c k=v commit`` and
``gh -R o/r pr create`` miss a literal ``git commit *`` / ``gh pr create *``), and that filter is
best-effort too: Claude Code runs the hook anyway for commands it cannot fully
parse (unquoted ``$VAR``, ``$(...)``, backticks). Each guard therefore gates
itself on a real commit at a command position, and the prefix guard extracts
the message without a line-bound ``sed`` so multi-line messages parse.
"""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

import pytest
from devcontainer_config import REPO_ROOT

HOOKS = REPO_ROOT / "plugins/ralph/hooks"
LIVE = REPO_ROOT / ".claude/hooks"
GUARDS = ["commit-msg-guard.sh", "commit-prefix-guard.sh"]
COMMIT = "git" + " commit"
TRAILER = "Co-Authored-" + "By: someone <x@y>"


def run_guard(name: str, command: str, cwd: Path | None = None) -> str:
    """Run a plugin guard with ``command`` as tool_input and return stdout."""
    payload = json.dumps({"tool_name": "Bash", "tool_input": {"command": command}})
    result = subprocess.run(
        ["bash", str(HOOKS / name)],
        input=payload,
        capture_output=True,
        text=True,
        cwd=cwd,
        check=True,
    )
    return result.stdout


@pytest.fixture
def task_repo(tmp_path: Path) -> Path:
    """A git repo with one commit, checked out on branch ``task-99-feature``."""
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    identity = ["-c", "user.name=t", "-c", "user.email=t@t"]
    subprocess.run(
        [
            "git",
            "-C",
            str(tmp_path),
            *identity,
            "commit",
            "-q",
            "--allow-empty",
            "-m",
            "init",
        ],
        check=True,
    )
    subprocess.run(
        ["git", "-C", str(tmp_path), "checkout", "-q", "-b", "task-99-feature"],
        check=True,
    )
    return tmp_path


def is_deny(output: str) -> bool:
    """True when ``output`` is the PreToolUse deny JSON."""
    return (
        bool(output)
        and json.loads(output)["hookSpecificOutput"]["permissionDecision"] == "deny"
    )


# --- commit-msg-guard -------------------------------------------------------


@pytest.mark.parametrize(
    "command",
    [
        f'backlog task create "Ban trailers" -d "Forbid {TRAILER} and Generated with Claude Code"',
        f'backlog task edit 5 --append-notes "Policy: no {TRAILER}; see {COMMIT} hook" $(date)',
        f"python3 - <<'EOF'\nprint('{TRAILER}')\nprint('## Test plan')\nEOF",
        f'echo "{COMMIT} -m x {TRAILER}"',
    ],
)
def test_msg_guard_ignores_non_commit(command: str) -> None:
    assert run_guard("commit-msg-guard.sh", command) == ""


@pytest.mark.parametrize(
    "command",
    [
        f'{COMMIT} -m "fix: stuff\n\n{TRAILER}"',
        f'{COMMIT} -m "fix: stuff\n\n## Test plan\n- step"',
        f"cd /tmp && {COMMIT} -m \"$(cat <<'EOF'\nfix\n\n{TRAILER}\nEOF\n)\"",
        f'gh pr create --title "fix" --body "stuff\n{TRAILER}"',
        f'gh -R owner/repo pr create --body "stuff\n{TRAILER}"',
        f'gh --repo owner/repo pr create --body "stuff\n{TRAILER}"',
        f'gh --repo=owner/repo pr create --body "stuff\n{TRAILER}"',
        f'gh pr -R owner/repo create --body "stuff\n{TRAILER}"',
        f'gh -R owner/repo pr --repo owner/repo create --body "stuff\n{TRAILER}"',
        'git -C /tmp commit -m "x\nGenerated with Claude Code"',
    ],
)
def test_msg_guard_denies_real_commit(command: str) -> None:
    assert is_deny(run_guard("commit-msg-guard.sh", command))


@pytest.mark.parametrize(
    "command",
    [
        f'gh pr list --search "{TRAILER}"',
        f'gh -R owner/repo pr view 5 --comments # {TRAILER}',
        f'gh repo view owner/repo --json description # {TRAILER}',
        f'gh -R owner/repo issue create --body "pr create {TRAILER}"',
        f'gh pr -R owner/repo list --label create # {TRAILER}',
    ],
)
def test_msg_guard_ignores_non_pr_create_gh(command: str) -> None:
    assert run_guard("commit-msg-guard.sh", command) == ""


def test_msg_guard_allows_clean_commit() -> None:
    assert run_guard("commit-msg-guard.sh", f'{COMMIT} -m "task-42: fix"') == ""


# --- commit-prefix-guard ----------------------------------------------------


@pytest.mark.parametrize(
    "command",
    [
        f'{COMMIT} -m "task-99: subject\n\nbody line one\nbody line two"',
        f"{COMMIT} -m 'task-99: subject\n\nbody'",
        f'{COMMIT} -am "task-99: subject"',
        f'{COMMIT} --message="task-99: subject\n\nbody"',
        f"{COMMIT} -F - <<'EOF'\ntask-99: subject\n\nbody\nEOF",
        f'{COMMIT} -m "$(cat <<\'EOF\'\ntask-99: subject\n\nbody with "quotes"\nEOF\n)"',
        f"{COMMIT} <<EOF\n  task-99: subject\nEOF",
        f'{COMMIT} -m "Merge branch master into task-99"',
    ],
)
def test_prefix_guard_allows_prefixed(task_repo: Path, command: str) -> None:
    assert run_guard("commit-prefix-guard.sh", command, task_repo) == ""


@pytest.mark.parametrize("prefix", ["", "task-12: "])
@pytest.mark.parametrize(
    "template",
    [
        '{c} -m "{p}subject"',
        '{c} -m "{p}subject\n\nbody\nmore"',
        "{c} -m '{p}subject\n\nbody'",
        '{c} --message="{p}subject\n\nbody"',
        "{c} -F - <<'EOF'\n{p}subject\nbody\nEOF",
        "{c} --message={p}subject",
    ],
)
def test_prefix_guard_denies_bad_prefix(
    task_repo: Path, template: str, prefix: str
) -> None:
    output = run_guard(
        "commit-prefix-guard.sh", template.format(c=COMMIT, p=prefix), task_repo
    )
    assert is_deny(output)
    assert "task-99" in output


@pytest.mark.parametrize(
    ("content", "denied"), [("task-99: subject\n\nbody\n", False), ("subject\n", True)]
)
@pytest.mark.parametrize("flag", ["-F {f}", "--file={f}", "--file {f}"])
def test_prefix_guard_reads_message_file(
    task_repo: Path, content: str, denied: bool, flag: str
) -> None:
    (task_repo / "msg.txt").write_text(content)
    command = f"{COMMIT} " + flag.format(f="msg.txt")
    assert is_deny(run_guard("commit-prefix-guard.sh", command, task_repo)) is denied


@pytest.mark.parametrize(
    "command",
    [
        f"backlog task edit 5 --append-notes \"Use {COMMIT} -m 'task-N: subject'\"",
        f'backlog task edit 5 --append-notes "ran: cd x && {COMMIT} -m foo" $(date)',
        f"python3 - <<'EOF'\nimport os\nos.system('{COMMIT} -m foo')\nEOF",
        "kill 1",
    ],
)
def test_prefix_guard_ignores_mentions(task_repo: Path, command: str) -> None:
    assert run_guard("commit-prefix-guard.sh", command, task_repo) == ""


@pytest.mark.parametrize(
    "command",
    [
        f"{COMMIT}",
        f"{COMMIT} --amend --no-edit",
        f'{COMMIT} -m "$MSG"',
        f"{COMMIT} -F missing.txt",
    ],
)
def test_prefix_guard_allows_unextractable(task_repo: Path, command: str) -> None:
    assert run_guard("commit-prefix-guard.sh", command, task_repo) == ""


def test_prefix_guard_ignores_master(tmp_path: Path) -> None:
    subprocess.run(["git", "init", "-q", "-b", "master", str(tmp_path)], check=True)
    assert run_guard("commit-prefix-guard.sh", f'{COMMIT} -m "random"', tmp_path) == ""


@pytest.mark.parametrize("name", GUARDS)
def test_live_copy_matches_the_plugin(name: str) -> None:
    assert (LIVE / name).read_bytes() == (HOOKS / name).read_bytes()


# --- lexer edge cases (task-reviewer round 1) -------------------------------

BAD = f'{COMMIT} -m "bad\n\n{TRAILER}"'


@pytest.mark.parametrize(
    "prefix",
    [
        "if true; then ",
        "if false; then :; else ",
        "{ ",
        "! ",
        "time ",
        "FOO=1 ",
        "cat <<<abc; ",
        "echo $((1<<3)); ",
        "cat <<'END-MSG'\nhi\nEND-MSG\n",
        "\\",
        "cd . &&\n",
    ],
)
def test_guards_see_commit_after_shell_syntax(task_repo: Path, prefix: str) -> None:
    command = prefix + BAD
    assert is_deny(run_guard("commit-msg-guard.sh", command, task_repo))
    assert is_deny(run_guard("commit-prefix-guard.sh", command, task_repo))


@pytest.mark.parametrize(
    ("command", "denied"),
    [
        (f"{COMMIT} --author=\"A -mB <a@b>\" -m 'task-99: ok'", False),
        (f'{COMMIT} -C HEAD -m "task-99: ok"', False),
        (f'{COMMIT} -m "task-99: ok" 2>&1 && git log -m "x"', False),
        (f'{COMMIT} --no-edit && foo -m "x"', False),
        (f'{COMMIT} -m "task-99: a) b\n\nbody"', False),
        (f"{COMMIT} -m \"$(cat <<'EOF'\nwip (draft\nEOF\n)\"", True),
        (f"{COMMIT} -mwip", True),
        (f'{COMMIT} -m "" ', False),
    ],
)
def test_prefix_guard_option_parsing(
    task_repo: Path, command: str, denied: bool
) -> None:
    assert is_deny(run_guard("commit-prefix-guard.sh", command, task_repo)) is denied


# The two guards' shared lexer block is pinned identical by the bats case
# "commit-msg-guard and commit-prefix-guard share an identical lexer".


# --- git global options and the widened Bash(git *) filter (TASK-325) -------

GLOBAL_OPTS = [
    "git -c user.name=x -c user.email=y commit",
    "git -C . commit",
    "git --git-dir=.git commit",
    "git --work-tree=. commit",
]


@pytest.mark.parametrize("git_commit", GLOBAL_OPTS)
def test_guards_see_commit_after_git_global_options(
    task_repo: Path, git_commit: str
) -> None:
    assert is_deny(
        run_guard("commit-prefix-guard.sh", f'{git_commit} -m "no prefix"', task_repo)
    )
    assert (
        run_guard("commit-prefix-guard.sh", f'{git_commit} -m "task-99: ok"', task_repo)
        == ""
    )
    bad = f'{git_commit} -m "task-99: ok\n\n{TRAILER}"'
    assert is_deny(run_guard("commit-msg-guard.sh", bad, task_repo))


@pytest.mark.parametrize(
    ("command", "denied"),
    [
        (f"{COMMIT} -m $'no prefix\\n\\nbody'", True),
        (f"{COMMIT} -m $'task-99: ok\\n\\nbody'", False),
        (f'{COMMIT} -m "task-99: one" && {COMMIT} --allow-empty -m "two"', True),
        (
            f'{COMMIT} -m "task-99: one"; {COMMIT} --allow-empty -m "task-99: two"',
            False,
        ),
    ],
)
def test_prefix_guard_ansi_c_and_chained(
    task_repo: Path, command: str, denied: bool
) -> None:
    assert is_deny(run_guard("commit-prefix-guard.sh", command, task_repo)) is denied


@pytest.mark.parametrize(
    "command",
    [
        "git status --short",
        "git log --oneline --grep commit",
        'git -c core.pager=cat log -m --format="%s commit"',
        "git checkout -b task-99-commit",
    ],
)
def test_guards_allow_non_commit_git(task_repo: Path, command: str) -> None:
    for name in GUARDS:
        assert run_guard(name, command, task_repo) == ""


# --- each commit against the branch of its own directory (TASK-352) ---------


def run_guard_at(command: str, cwd: Path, payload_cwd: Path | None) -> str:
    """Run the prefix guard from ``cwd`` with ``payload_cwd`` as the payload's cwd."""
    payload: dict[str, object] = {
        "tool_name": "Bash",
        "tool_input": {"command": command},
    }
    if payload_cwd is not None:
        payload["cwd"] = str(payload_cwd)
    result = subprocess.run(
        ["bash", str(HOOKS / "commit-prefix-guard.sh")],
        input=json.dumps(payload),
        capture_output=True,
        text=True,
        cwd=cwd,
        check=True,
    )
    return result.stdout


@pytest.fixture
def trees(tmp_path: Path) -> dict[str, Path]:
    """A main tree on ``task-350``, its worktree on ``task-349``, a master repo and a plain dir."""
    main, other, plain = tmp_path / "main", tmp_path / "other", tmp_path / "plain"
    identity = ["-c", "user.name=t", "-c", "user.email=t@t"]
    for repo in (main, other):
        subprocess.run(["git", "init", "-q", "-b", "master", str(repo)], check=True)
        subprocess.run(
            [
                "git",
                "-C",
                str(repo),
                *identity,
                "commit",
                "-q",
                "--allow-empty",
                "-m",
                "init",
            ],
            check=True,
        )
    subprocess.run(
        ["git", "-C", str(main), "checkout", "-q", "-b", "task-350"], check=True
    )
    subprocess.run(
        [
            "git",
            "-C",
            str(main),
            "worktree",
            "add",
            "-q",
            "-b",
            "task-349",
            str(main / "wt"),
        ],
        check=True,
    )
    plain.mkdir()
    return {"main": main, "wt": main / "wt", "other": other, "plain": plain}


@pytest.mark.parametrize(
    ("template", "subject", "denied"),
    [
        ("git -C {wt} commit -m {s}", "task-349: x", False),
        ("git -C {wt} commit -m {s}", "task-350: x", True),
        ("git -C wt commit -m {s}", "task-349: x", False),
        ("git -C {other} -C ../main/wt commit -m {s}", "task-350: x", True),
        ("cd {wt} && git commit -m {s}", "task-349: x", False),
        ("cd {wt} && git commit -m {s}", "task-350: x", True),
        ("cd {wt}; git commit -m {s}", "task-349: x", False),
        ("cd {wt}; git commit -m {s}", "task-350: x", True),
        ("cd wt\ngit commit -m {s}", "task-350: x", True),
        ("cd {other} && cd ../main/wt && git commit -m {s}", "task-349: x", False),
        ("git -C {other} commit -m {s}", "anything", False),
        ("cd {other} && git commit -m {s}", "anything", False),
        ("builtin cd {wt} && git commit -m {s}", "task-349: x", False),
        ("builtin cd {wt} && git commit -m {s}", "task-350: x", True),
        ("true && cd {wt} && git commit -m {s}", "task-350: x", True),
        ("git commit -m {s}", "GIT_DIR=x", True),
        ("echo GIT_DIR=x; git commit -m {s}", "bad", True),
        (
            "git -C {wt} commit -m {s} && git commit -m 'task-350: y'",
            "task-349: x",
            False,
        ),
        (
            "git -C {wt} commit -m {s} && git commit -m 'task-349: y'",
            "task-349: x",
            True,
        ),
    ],
)
def test_prefix_guard_uses_the_commit_directory(
    trees: dict[str, Path], template: str, subject: str, denied: bool
) -> None:
    command = template.format(s=f"'{subject}'", **trees)
    output = run_guard_at(command, trees["main"], trees["main"])
    assert is_deny(output) is denied
    if denied and "-C {wt}" in template and "&&" not in template:
        assert "task-349" in output


@pytest.mark.parametrize(("payload", "denied"), [("wt", False), (None, True)])
def test_prefix_guard_starts_from_payload_cwd(
    trees: dict[str, Path], payload: str | None, denied: bool
) -> None:
    payload_cwd = trees[payload] if payload else None
    output = run_guard_at("git commit -m 'task-349: x'", trees["main"], payload_cwd)
    assert is_deny(output) is denied
    output = run_guard_at("git commit -m 'random'", trees["other"], trees["main"])
    assert is_deny(output)


@pytest.mark.parametrize(
    "template",
    [
        'cd "$X" && git commit -m bad',
        'git -C "$(pwd)" commit -m bad',
        "git -C `pwd` commit -m bad",
        "pushd {main} && git commit -m bad",
        "popd; git commit -m bad",
        "(cd {main} && git commit -m bad)",
        "(cd {main}) && git commit -m bad",
        "cd {main} | cat && git commit -m bad",
        "cd {main} || exit; git commit -m bad",
        "GIT_DIR={main}/.git git commit -m bad",
        "GIT_WORK_TREE={main} git commit -m bad",
        "export GIT_DIR={main}/.git; git commit -m bad",
        "true || cd {main} && git commit -m bad",
        "true && cd {main}; git commit -m bad",
        "git -C {plain} commit -m bad",
        "cd {plain} && git commit -m bad",
    ],
)
def test_prefix_guard_allows_unresolved_directory(
    trees: dict[str, Path], template: str
) -> None:
    command = template.format(**trees)
    assert run_guard_at(command, trees["main"], trees["main"]) == ""
    assert is_deny(run_guard_at("git commit -m bad", trees["main"], trees["main"]))
