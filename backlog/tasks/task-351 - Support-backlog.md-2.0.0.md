---
id: TASK-351
title: Support backlog.md 2.0.0
status: To Do
assignee: []
created_date: '2026-12-20T08:33:17Z'
updated_date: '2026-12-20T09:52:01Z'
labels: []
dependencies:
  - TASK-349
  - TASK-350
priority: medium
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
## Why

backlog.md 2.0.0 (Homebrew shipped it 2026-12-20) changes behaviour Ralph relies on. Another Ralph project reported it, and every finding below was reproduced against scratch copies of this repo's backlog with 1.57.4 and 2.0.0 side by side. TASK-349 pins the devcontainer to 1.57.4 and TASK-350 moves the task picker to `--json`. This task makes the rest of Ralph work on 2.0.0 while still working on 1.57.4 (hosts upgrade at different times), then lifts the pin.

## Findings to fix

1. **Assignees in `plugins/ralph/scripts/shared-backlog.sh`.** 2.0.0 refuses `backlog task edit N -a ""` ("Cannot use an empty value with --assignee. Use --clear-assignees to remove all assignees."). Replacing or clearing an existing assignee also needs a confirmation token: "TASK-4 is assigned to @bob. Replace the assignment with @carol? Repeat this command with --take-over 30ccc58723458fc7f2a42f1e to confirm." 1.57.4 has neither `--clear-assignees` nor `--take-over`, and `-a ""` clears there. Under 2.0.0 every `release` fails, and a `claim` fails on a task that carries a bare `@claude`. The script already reads frontmatter itself (`fm_scalar`, `fm_list`, `assignees`), so its own checks are unaffected.
2. **`plugins/ralph/skills/ralph-handoff/scripts/handoff-create.sh`, local mode.** It reads the new ID only from `^Task TASK-N - `. 2.0.0's `task create --plain` prints `Created task TASK-6` and then `File: …`. Parse both forms, as `create_apply` in shared-backlog.sh already does.
3. **ralph-init's `backlog init`.** Init runs `backlog init <name> --defaults --agent-instructions none`. 2.0.0 answers "error: unknown option '--agent-instructions'", and its help says init "Creates or updates the Backlog directory, config.yml, and AGENTS.md (plus CLAUDE.md when already present)". Init must work with both versions and must leave the CLAUDE.md that ralph-init generates untouched (mind the order of the steps).
4. **AGENTS.md (owner decision: ignore it when untracked).** Every 2.0.0 command (not `--version`) creates AGENTS.md, or appends this block to an existing one. Its version stamp changes with each backlog release. No config key or flag turns this off in 2.0.0. It does not touch CLAUDE.md outside `init`.

```text
<!-- BACKLOG.MD GUIDELINES START -->
<!-- backlog.md-instructions-version: 2.0.0 -->
## Backlog.md
...
<!-- BACKLOG.MD GUIDELINES END -->
```

ralph-init adds `/AGENTS.md` to `.gitignore` when the project does not track an AGENTS.md (Init, plus Upgrade U4 and U5 per the parity rule). A project that tracks one commits backlog's block once. This repo tracks AGENTS.md, so it commits the block.
5. **Frontmatter.** 2.0.0 edits add `field_updated_at` and `workflow_history` to task frontmatter. 1.57.4 keeps both on later edits. Check that shared-backlog `integrate` and the post-commit `Commit:` hook cope with them.
6. **Tests that assert the 1.x plain layout**, e.g. `tests/shell/stage1/shared-backlog-test.sh` greps `^Assignee: $winner$` in `task view --plain`.
7. **Lift the pin.** Set `BACKLOG_MD_VERSION` to 2.0.0 in the template `devcontainer.json` and in this repo's `.devcontainer/devcontainer.json`. U4's never-downgrade rule then moves projects on 1.57.4 forward.

Already unaffected: task-validator and ralph-review read task files, not CLI output. The ralph-task self-check `grep -A20 "Acceptance"` still matches 2.0.0's `## Acceptance Criteria`. Read commands and `backlog doctor` rewrote no task file in a full copy of this repo's backlog.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 shared-backlog.sh claim and release work with backlog.md 1.57.4 and 2.0.0: release clears the assignees, claim replaces a bare @claude, and claiming a task held by another holder is still refused without --force; the shared-backlog shell suites pass with each version first on PATH, recorded in the notes
- [ ] #2 handoff-create.sh local mode reads the new task ID from both create outputs ('Task TASK-N - ...' and 'Created task TASK-N'), with a test for each
- [ ] #3 ralph-init Init initializes a scratch project with backlog.md 1.57.4 and with 2.0.0, and backlog leaves the generated CLAUDE.md unchanged; both runs are recorded in the notes
- [ ] #4 ralph-init adds /AGENTS.md to .gitignore when the project tracks no AGENTS.md (Init step and Upgrade U4 with a U5 label) and adds no ignore line when it tracks one; a test covers both cases
- [ ] #5 This repo's tracked AGENTS.md carries backlog 2.0.0's guidelines block, so 'backlog task list --plain' with 2.0.0 leaves 'git status --short' empty
- [ ] #6 Tests that assert the 1.x plain layout (e.g. the ^Assignee: grep in tests/shell/stage1/shared-backlog-test.sh) pass with both versions
- [ ] #7 The template devcontainer.json and this repo's .devcontainer/devcontainer.json set BACKLOG_MD_VERSION to 2.0.0, and on a host with docker a fresh assembly builds and 'docker run --rm <image> backlog --version' prints 2.0.0; recorded in the notes (host-run)
- [ ] #8 uv run ruff check . and uv run pytest pass with backlog.md 1.57.4, and the backlog-dependent tests also pass with 2.0.0 first on PATH (recorded in the notes)
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
From the TASK-349 review: ralph-init SKILL.md's host prerequisites still install backlog.md with no version (npm install -g backlog.md, near the top of SKILL.md). The devcontainer pin is BACKLOG_MD_VERSION in devcontainer.json since 0.27.0 (TASK-349); when this task lifts it to 2.0.0, also say which backlog.md versions a host may run (TASK-350's preflight refuses a CLI without --json and names the minimum release).
<!-- SECTION:NOTES:END -->
