---
id: TASK-346
title: >-
  Ignore Obsidian appearance and core-plugins in the ralph-init gitignore
  entries
status: Done
assignee: []
created_date: '2026-11-16T06:00:00Z'
updated_date: '2026-11-29T11:09:43Z'
labels: []
dependencies: []
priority: low
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
## Why

ralph-init step 3.9 tells a Documentation or Mixed project to append an Obsidian block to .gitignore that ignores vault-local state: workspace.json, workspace-mobile.json, plugins/ and community-plugins.json. Obsidian also writes .obsidian/appearance.json (theme, fonts, CSS snippet toggles) and .obsidian/core-plugins.json (which core plugins are on) per machine. In the anketa project both files show up as untracked in git status after Obsidian opens the vault, and the owner does not want them tracked. The template should ignore them like the other vault-local files, so every bootstrapped project gets it.

## Scope

In scope:
- add two lines to the Obsidian block in step 3.9 of plugins/ralph/skills/ralph-init/SKILL.md, after .obsidian/community-plugins.json:

```gitignore
.obsidian/appearance.json
.obsidian/core-plugins.json
```

- if a test or a template copy pins the list of Obsidian ignore entries, update it the same way (R11 template parity)

Out of scope:
- tracked Obsidian files the step 3.9 config creates on purpose (app.json, hotkeys.json, snippets/) — keep them tracked
- migrating existing projects' .gitignore files; the ralph-init upgrade path picks the lines up as it does other appended entries

## Files

- `plugins/ralph/skills/ralph-init/SKILL.md` (exists) — step 3.9, the Obsidian block under «Also append these entries to .gitignore»

## Source

Source: /Users/paul/Private/Alfa/Projects/design/anketa@2f3b1ca1a153
Source task (read-only context, do NOT modify): /Users/paul/Private/Alfa/Projects/design/anketa/backlog/tasks/task-24 - Ignore-Obsidian-appearance-and-core-plugins-settings.md

## Before starting (destination Claude validation checklist)

Before running this task, verify:
1. All `(exists)` file paths in the Files section still exist in this repo.
2. Each AC is objectively pass/fail (a grep, test invocation, build command, or visible behavior — not "works correctly").
3. All dependencies in the task's frontmatter are status=Done.
4. Out-of-scope items are not accidentally pulled in by ambiguous AC.

If anything is unclear or any check fails: STOP and ask the user. Do NOT start work blindly.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 grep -n 'obsidian/appearance.json' plugins/ralph/skills/ralph-init/SKILL.md finds the line inside the step 3.9 Obsidian .gitignore block
- [x] #2 grep -n 'obsidian/core-plugins.json' plugins/ralph/skills/ralph-init/SKILL.md finds the line inside the step 3.9 Obsidian .gitignore block
- [x] #3 The block still lists .obsidian/workspace.json, .obsidian/workspace-mobile.json, .obsidian/plugins/ and .obsidian/community-plugins.json, and does not list app.json, hotkeys.json or snippets/
- [x] #4 uv run pytest passes
- [x] #5 Upgrade Mode U4 in plugins/ralph/skills/ralph-init/SKILL.md appends .obsidian/appearance.json and .obsidian/core-plugins.json to .gitignore when the project has .obsidian/ and the line is absent (never a duplicate), and U5 names the outcome in the .gitignore label; a test under tests/python/ pins the step
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Owner decision (2026-11-29): add the upgrade step too. The Out-of-scope claim that the ralph-init upgrade path picks the lines up is wrong: U2 skips .gitignore as append-only, and upgrade appends a line only where a U4 step does it explicitly (the .venv/ step in Upgrade Mode U4). So U4 gets a step, in that same shape, that appends .obsidian/appearance.json and .obsidian/core-plugins.json to .gitignore in a project that has .obsidian/, only when each line is absent; U5 labels .gitignore accordingly. See AC #5.

Plan: add the two lines to the step 3.9 block; add a U4 'Obsidian per-machine settings on upgrade' step after the .venv/ step (append each absent line when .obsidian/ exists) and a U5 label; pin both in tests/python/test_obsidian_gitignore_entries.py. No template copy of the block exists (grep community-plugins under templates/ and .claude/ finds nothing).

Commit: `abe8da4` - task-346: ignore Obsidian appearance and core-plugins settings on init and upgrade

Commit: `eea1352` - task-346: clarify the Obsidian upgrade step wording

Review 1 (abe8da4): CHANGES REQUESTED. The diff meets all five AC; the minor wording point is fixed in the next commit. BLOCKER outside this branch: R-INFRA-6 flags the unpushed owner commit 0d6ed47 'Add task-346 and task-347' on master (no 'task-N: ' subject prefix, not covered by a Review: APPROVED note). The branch cannot clear it. Owner decision: reword 0d6ed47 before pushing (e.g. 'task-346: add task-346 and task-347') or move master_provenance_since in .claude/task-reviewer.conf to 0d6ed47. Then re-run task-reviewer, and if APPROVED, finish Done + merge (bump-version --auto, merge --no-ff, --tag). Task left In Progress, not merged.

Review 2 (f3afe6b): CHANGES REQUESTED, the same single blocker. All five AC are met (pytest 1613 passed / 4 skipped, ruff clean, the 6 new tests pass). R-INFRA-6 still flags master commit 0d6ed47 'Add task-346 and task-347': its subject has no task-N: prefix. Needs an owner action, which this branch cannot take: reword 0d6ed47 (e.g. 'task-346: add task-346 and task-347') and rebase task-346, or move master_provenance_since in .claude/task-reviewer.conf to 0d6ed47. Then re-run task-reviewer and, if APPROVED, finish Done and merge. Task left In Progress, not merged.

Commit: `c4184f0` - task-346: point the Mixed-type note at step 3.9 and say the Obsidian upgrade step needs no devcontainer

Rebased onto beab5cd (master's task-file commit, reworded from 0d6ed47 to carry the task-346: prefix that R-INFRA-6 requires). Old -> new SHAs: abe8da4 -> 67f220f, eea1352 -> aff6600, f3afe6b -> 2aaa628, d2e4c8e -> e1291df. master-provenance.sh on master: ok beab5cd task-file commit.

Review 3 (e1291df): CHANGES REQUESTED. B1: SKILL.md:102 said the Obsidian config is step 3.8; fixed to step 3.9. M2: the U4 Obsidian step now says it applies with or without .devcontainer/. B2: AC #4 full suite on e1291df: uv run ruff check . -> All checks passed; uv run pytest -q -> 1606 passed, 8 skipped, 3 failed inside the macOS sandbox (pty, /bin/ps, mktemp in /tmp denied). Those three run outside the sandbox: uv run pytest -q plugins/ralph/skills/ralph-run/tests/test_claims.py::test_the_delegated_holder_claims_inside_the_container tests/python/test_shared_backlog_enable.py::test_enable_asks_once_for_the_holder_on_a_terminal tests/python/test_shared_backlog_recovery.py::test_recovery_suite_passes -> 3 passed.

Review: APPROVED da50b3cc8fc2fdcca6d0c23957b62f126b562586

Final gate on da50b3c: uv run ruff check . -> All checks passed; uv run pytest -q -> 1606 passed, 8 skipped, 3 failed inside the macOS sandbox only; the three sandbox-bound IDs outside the sandbox -> 3 passed. Review 4 (da50b3c) APPROVED, score 9; its one minor note (the test could also pin the 'with or without .devcontainer/' wording) is optional and not taken.

Commit: `53e6083` - task-346: bump plugin version to 0.25.15 (patch)
<!-- SECTION:NOTES:END -->
