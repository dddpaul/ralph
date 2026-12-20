---
id: TASK-352
title: Check commit prefixes against the branch of the commit's own directory
status: To Do
assignee: []
created_date: '2026-12-20T14:04:02Z'
labels: []
dependencies: []
priority: medium
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
## Why

`commit-prefix-guard.sh` (PreToolUse on `Bash(git *)`) refuses a commit on a `task-N` branch whose subject does not start with `task-N: `. It reads the branch once, in the hook's own working directory:

```bash
branch=$(git rev-parse --abbrev-ref HEAD 2>/dev/null || echo unknown)
case "$branch" in task-*) ;; *) exit 0;; esac
```

That is the session's directory, not the directory the commit runs in. A commit into another worktree or clone is checked against the wrong branch:

- With the main tree on `task-350` and a worktree on `task-349`, `git -C <worktree> commit -m "task-349: …"` (or `cd <worktree> && git commit -m "task-349: …"`) is refused with "commit message on task-350 branch must start with `task-350: `". This blocked recording a finished AC in a worktree while a Ralph run held the main tree.
- The reverse slips through: with the session directory on master, a commit into a worktree on `task-N` with any subject is allowed. The git `commit-msg` hook has no prefix check, so this guard is the only one.

## What to build

Check each `git commit` the lexer finds against the branch of the directory that commit runs in:

1. Start from the payload's `cwd` (`jq -r '.cwd // empty'`), else the hook's `$PWD`.
2. Apply a literal `cd <dir>` from an earlier simple command of the same command line when it reaches the commit through `&&`, `;` or a newline, outside parentheses and pipes. A relative path resolves against the current directory.
3. Apply each `git -C <dir>` option of that git invocation in order, each relative to the previous one, as git does.
4. Read the branch with `git -C "$dir" rev-parse --abbrev-ref HEAD`. Only a `task-*` branch is checked, as today.

Decisions:

- **Unresolved directory: allow.** This covers a `cd` or `-C` argument that is not a literal path (holds `$`, `$(…)` or a backtick), `pushd`/`popd`, a `cd` inside parentheses or across a pipe, `--git-dir`/`--work-tree` or a `GIT_DIR=`/`GIT_WORK_TREE=` prefix, and a directory that is not a git work tree. In all of these the guard exits 0, the same rule it already follows for a message it cannot read, because a false deny blocks legitimate work.
- **Each commit on its own branch.** Several commits in one command line are each checked against their own directory.
- **Message unchanged.** The deny text keeps naming the branch of the refused commit.
- **Shared lexer.** The block between `# >>> shared command lexer` and `# <<< shared command lexer` is byte-identical in `commit-msg-guard.sh` and `commit-prefix-guard.sh` (bats test from TASK-281). If segment separators need recording (for example the operator before each segment), change the block in all four copies. Otherwise keep the directory logic outside the block.
- **Two copies.** `plugins/ralph/hooks/commit-prefix-guard.sh` and the live `.claude/hooks/commit-prefix-guard.sh` stay byte-identical (`tests/unit/template-parity.bats` `exact` row).
- **Portability.** bash 3.2 and BSD/GNU tools per R-INFRA-3.

Out of scope: `master-branch-guard.sh` (it already resolves the project root through `RALPH_PROJECT_ROOT`/`CLAUDE_PROJECT_DIR`) and a git-level prefix check in the `commit-msg` hook.

## Test setup

`tests/python/test_commit_guards.py` runs the guard with a payload of only `tool_input` and a `cwd=` for the subprocess. Add cases with a real repo on a `task-350` branch plus a `git worktree add` on `task-349`, and one on master, and pass the payload `cwd` as well as the subprocess cwd.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 With the session directory on task-350 and a worktree on task-349, git -C <worktree> commit -m "task-349: x" is allowed and git -C <worktree> commit -m "task-350: x" is denied (pytest with a real repo and worktree)
- [ ] #2 cd <worktree> && git commit -m ... and cd <worktree>; git commit -m ... are checked against the worktree's branch, both outcomes covered by pytest
- [ ] #3 With the session directory on a task branch, a commit into a directory on master (git -C <dir> commit -m "anything") is allowed (pytest)
- [ ] #4 The payload cwd is the starting directory when present, and the hook's working directory otherwise; the existing commit-prefix tests in test_commit_guards.py and pretools-hooks.bats pass unchanged
- [ ] #5 A commit whose directory the guard cannot resolve (cd "$X" && git commit, git -C "$(pwd)" commit, pushd, a cd inside parentheses, GIT_DIR= prefix, a directory outside any git work tree) is allowed (pytest cases)
- [ ] #6 plugins/ralph/hooks/commit-prefix-guard.sh and .claude/hooks/commit-prefix-guard.sh are byte-identical, the shared lexer block stays byte-identical across all four guard copies, and bats tests/unit/template-parity.bats tests/unit/pretools-hooks.bats passes
- [ ] #7 uv run ruff check . and uv run pytest pass
<!-- AC:END -->
