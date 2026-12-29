---
id: TASK-360
title: Discard staged Obsidian changes too in the upgrade advice
status: In Progress
assignee: []
created_date: '2026-12-29T16:05:40Z'
updated_date: '2026-12-29T16:05:45Z'
labels: []
dependencies: []
priority: low
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
The upgrade step "Obsidian folder on upgrade" in ralph-init tells the user of another clone to discard local changes with `git checkout -- .obsidian` before pulling the commit that untracks the folder. That command restores from the index, so staged changes stay and the pull still stops. `git checkout HEAD -- .obsidian` restores both the index and the files. Follow-up of TASK-358; tried in a scratch repository: after the first command git status still shows the staged change, after the second it is clean.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 ralph-init SKILL.md gives git checkout HEAD -- .obsidian, and no longer git checkout -- .obsidian
- [ ] #2 A test runs the documented command on staged and unstaged changes in a clone and shows that the pull that untracks the folder then succeeds
- [ ] #3 uv run ruff check ., uv run pytest and bats tests/unit tests/integration tests/e2e pass
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Plan: change the command in SKILL.md; add a test that extracts it from the text and runs it in a clone before the pull.
<!-- SECTION:NOTES:END -->
