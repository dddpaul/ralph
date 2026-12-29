---
id: TASK-359
title: >-
  Name the files that block shared-backlog commands and add a docs rule for
  editor changes
status: Done
assignee: []
created_date: '2026-12-29T14:55:49Z'
updated_date: '2026-12-29T15:52:53Z'
labels: []
dependencies: []
priority: medium
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
## Why

Obsidian changes tracked notes by itself: its Live Preview table editor re-aligns a whole table with spaces when one cell is edited. `shared-backlog.sh` sync, claim and integrate then stop with "working tree has uncommitted changes; commit or stash them first" and do not say which files. In several documentation projects people and agents worked around this by hand each time, in different ways, because no rule says what to do. Reported by the sfacore-research project.

## What to change

1. `plugins/ralph/scripts/shared-backlog.sh`: when a command refuses because of uncommitted changes (`require_master_clean` and the same check in `cmd_renumber`), keep the message and list the changed tracked files under it, one per line. Mark a file whose changes are whitespace only, that is, `git diff HEAD --quiet` reports a change and `git diff -w HEAD` prints no hunk for it. Mode changes, added, deleted, renamed and binary files are never marked. Cap the list at 20 files and say how many more there are. The exit code stays the same, and nothing is stashed, restored or committed.
2. `plugins/ralph/skills/ralph-init/templates/root/CLAUDE.conventions.docs.md`: a short section on changes the agent did not make:
   - whitespace-only table alignment: tell the user and ask whether to stash or discard it; never do either silently, since the file may be open in the editor and spaces can carry meaning in Markdown (a hard line break, a nested list, a code block);
   - text changes: they are the user's work. Keep them word for word, do not mix them into an unrelated task, and ask which task they belong to;
   - do not edit notes in the project folder while Ralph runs there: Ralph switches branches in the same folder, so an edit lands on the task branch or blocks publishing.
3. README, where the shared-backlog commands are described: one sentence on the file list.

## Scope cuts

- No automatic stash or restore (owner's decision).
- Running Ralph in its own copy of the project is a separate design discussion, not part of this task.
- Existing projects keep their CLAUDE.md as it is: upgrade does not touch the part below "Project-Specific". The file list reaches them with the plugin.

The script must run under macOS bash 3.2 and with file names that hold spaces and Cyrillic letters.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 With uncommitted changes, sync, claim, integrate and renumber still refuse with the same exit code and list each changed tracked file
- [x] #2 A file with only whitespace changes is marked as such; a text change, a mode change, a deleted file and a staged new file are not
- [x] #3 A changed file with spaces and Cyrillic letters in its name is listed readably
- [x] #4 With more than 20 changed files the list stops at 20 and gives the number of the rest
- [x] #5 The refused command leaves git status, the stash list and the file contents unchanged
- [x] #6 CLAUDE.conventions.docs.md has the rules for whitespace-only changes, for text changes, and for editing notes during a Ralph run
- [x] #7 Tests in tests/python cover the refusal output
- [x] #8 uv run ruff check ., uv run pytest and bats tests/unit tests/integration tests/e2e pass
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Plan: (1) shared-backlog.sh: a die_dirty helper prints the existing message, then lists changed tracked files from 'git status --porcelain -z' (names raw, so spaces and Cyrillic stay readable), marks whitespace-only ones, caps at 20; require_master_clean and cmd_renumber use it. (2) CLAUDE.conventions.docs.md section on changes the agent did not make. (3) README sentence. (4) tests/python/test_shared_backlog_dirty.py.

Implemented: require_no_changes in shared-backlog.sh lists the changed tracked files (cap 20) and marks whitespace-only ones; the index is compared with HEAD as well, so a staged text change is never marked even when the working tree hides it. Results: ruff clean, pytest 1878 passed / 4 skipped, bats 288 ok. Not run under a real bash 3.2 (the container has bash 5.2); the code uses only 3.2 constructs.

Commit: `d9f3775` - task-359: list the files that block shared-backlog commands and add a docs rule for editor changes

Review: APPROVED b8e558cc4197603a2c29bcaae01ebdb2348339e9

Reviewer built bash 3.2.57 (Linux, GNU tools): the script parses and the 14 new tests pass with it. Minor finding left as is: the manual test in the docs section (git diff -w shows no hunk) also fits mode-only and binary changes; the rule asks the user in every case.

Commit: `85c37dd` - task-359: bump plugin version to 0.30.1 (patch)
<!-- SECTION:NOTES:END -->
