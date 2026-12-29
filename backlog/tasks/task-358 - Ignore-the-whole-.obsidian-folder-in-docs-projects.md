---
id: TASK-358
title: Ignore the whole .obsidian folder in docs projects
status: Done
assignee:
  - '@claude'
created_date: '2026-12-29T14:55:49Z'
updated_date: '2026-12-29T15:33:16Z'
labels: []
dependencies: []
priority: medium
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
## Why

ralph-init writes `.obsidian/app.json`, `.obsidian/hotkeys.json` and `.obsidian/snippets/wide-tables.css` for Documentation / Mixed projects and leaves them tracked; its `.gitignore` block lists only six other files of that folder. Obsidian rewrites `app.json` whenever a setting changes, so opening the vault leaves uncommitted changes. `shared-backlog.sh` sync, claim and integrate refuse to run on those, and any "commit everything" step would carry a personal setting into a task. Reported by the sfacore-research project, which now ignores the whole folder.

Owner's decision: ignore all of `.obsidian/`, and stop deriving "this is a docs project" from the folder where a clone may lack it.

## Side effect to fix in the same task

An ignored folder is absent in a fresh clone. Two things read it as the sign of a docs project:

- `plugins/ralph/agents/task-reviewer.md`: with `docs_rules` unset, the shared docs rules apply only when `.obsidian/` exists. A fresh clone would silently lose them. `docs_rules=on` in `.claude/task-reviewer.conf` removes the dependence; the `.gitignore` template already un-ignores that file.
- `plugins/ralph/skills/ralph-init/SKILL.md`, Upgrade Mode: Documentation / Mixed is detected through an existing `.obsidian/` directory. Find every such place.

## What to change

1. Init Step 3.9: the `.gitignore` block becomes one line, `.obsidian/`, with a comment on why. Init still writes the three files, as local defaults.
2. Init, Documentation / Mixed: write `docs_rules=on` to `.claude/task-reviewer.conf` unless the file already has a `docs_rules` line. Keep every other line.
3. Upgrade: a project counts as Documentation / Mixed when `.obsidian/` exists or the last `docs_rules` line in `.claude/task-reviewer.conf` is `docs_rules=on`. For such a project:
   - append `.obsidian/` to `.gitignore` when no line ignores the whole folder yet; leave the old single-file lines alone, they are harmless. This replaces the "Obsidian per-machine settings on upgrade" step;
   - add `docs_rules=on` to `.claude/task-reviewer.conf` when it has no `docs_rules` line. An explicit `docs_rules=off` stays;
   - when `git ls-files .obsidian` lists files, show them and ask before `git rm -r --cached .obsidian`. The files stay on disk. Default is no. A declined offer is made again at the next upgrade.
4. Before that question, warn about open branches: if a task branch still tracks these files and master no longer does, checking out the branch overwrites the local files with its version, and going back to master deletes them. List the local `task-*` branches, and recommend doing this step with none open, or after copying `.obsidian/` elsewhere. The same deletion happens in every other clone when it pulls the commit that untracks the files, so say to back the folder up there first.
5. U5 summary labels and README, where they describe this.

## Scope cuts

- No change to which files init writes, or to their content.
- No change to the `docs_rules` semantics in the reviewer: unset still falls back to the folder check.
- The master-branch guard's `.obsidian/` exemption stays.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Init Step 3.9 adds the single line .obsidian/ to .gitignore, and in a scratch git repo with that block git status shows nothing for app.json, hotkeys.json and snippets/wide-tables.css
- [x] #2 Init for Documentation / Mixed writes docs_rules=on to .claude/task-reviewer.conf only when the file has no docs_rules line, and keeps the other lines
- [x] #3 Upgrade treats a project without .obsidian/ but with docs_rules=on as Documentation / Mixed in every step that used the folder check
- [x] #4 Upgrade appends .obsidian/ to .gitignore once, and adds docs_rules=on only when no docs_rules line exists; a second upgrade changes neither file
- [x] #5 Upgrade lists tracked .obsidian files and asks, with no as the default, before git rm -r --cached .obsidian; the files stay on disk
- [x] #6 The upgrade text warns that switching to an older task branch and back, or pulling in another clone, can overwrite or delete the local files, and says to back them up
- [x] #7 tests/python/test_obsidian_gitignore_entries.py covers the new Init block and the upgrade step
- [x] #8 uv run ruff check ., uv run pytest and bats tests/unit tests/integration tests/e2e pass
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Plan: add scripts/docs-project.sh (detect/check/apply) used by Init Step 3.9 and Upgrade U2/U4; replace the per-machine step with an 'Obsidian folder on upgrade' step (append, warn, ask, untrack); rewrite tests/python/test_obsidian_gitignore_entries.py; README.

Commit: `9aef36a` - task-358: ignore the whole .obsidian folder and mark docs projects with docs_rules=on

Commit: `bfb6ad5` - task-358: report a reviewer conf that git still ignores and explain a stopped pull

Review: APPROVED bfb6ad5bc176cd908a6238f63273cea426157a49

Done: scripts/docs-project.sh (detect/check/apply) is shared by Init Step 3.9 and Upgrade U2/U4; the U4 step warns, asks (default no) and untracks. The upgrade branch's own merge also deletes the local files, so the warning covers it. ruff clean, pytest 1864 passed / 4 skipped, bats 288 ok. Follow-up: SKILL.md advice 'git checkout -- .obsidian' does not discard staged changes; 'git checkout HEAD -- .obsidian' probably would (untested).

Commit: `e473243` - task-358: bump plugin version to 0.30.0 (minor)
<!-- SECTION:NOTES:END -->
