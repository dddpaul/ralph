---
id: TASK-359
title: >-
  Name the files that block shared-backlog commands and add a docs rule for
  editor changes
status: To Do
assignee: []
created_date: '2026-12-29T14:55:49Z'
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
- [ ] #1 With uncommitted changes, sync, claim, integrate and renumber still refuse with the same exit code and list each changed tracked file
- [ ] #2 A file with only whitespace changes is marked as such; a text change, a mode change, a deleted file and a staged new file are not
- [ ] #3 A changed file with spaces and Cyrillic letters in its name is listed readably
- [ ] #4 With more than 20 changed files the list stops at 20 and gives the number of the rest
- [ ] #5 The refused command leaves git status, the stash list and the file contents unchanged
- [ ] #6 CLAUDE.conventions.docs.md has the rules for whitespace-only changes, for text changes, and for editing notes during a Ralph run
- [ ] #7 Tests in tests/python cover the refusal output
- [ ] #8 uv run ruff check ., uv run pytest and bats tests/unit tests/integration tests/e2e pass
<!-- AC:END -->
