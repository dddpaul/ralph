---
id: TASK-353
title: Default Ralph and refine model to Opus 5.6 (claude-opus-5-6)
status: Done
assignee: []
created_date: '2026-12-27T13:07:37Z'
updated_date: '2026-12-27T14:02:14Z'
labels: []
dependencies: []
priority: medium
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
## Why

The user asked for Claude Opus 5.6 as Ralph's default model. Anthropic's models overview (https://platform.claude.com/docs/en/about-claude/models/overview, checked 2026-12-27) lists Claude Opus 5.6 with API ID and alias `claude-opus-5-6`, 1M context, 128K output, $4 / $20 per MTok (the same price as Opus 5.5), adaptive thinking always on, default effort `medium`, and recommends it as the starting model for most workloads. Ralph and the refine loop still default to `claude-opus-5-5`.

This is the TASK-243 change one model forward: Ralph only forwards `--model <id>` to the agent CLI and sends no thinking, effort or sampling request parameters itself, so it is a string swap, a bump of the pinned Claude Code version (2.1.283 to 2.1.358, the first tested release that recognizes the new ID) and one live check.

## Scope

In scope:
- The orchestrator's `--model` argparse default becomes `claude-opus-5-6`.
- The refine loop's `--model` argparse default becomes `claude-opus-5-6`.
- The two tests that assert the default string.
- The docs that publish the default: the ralph-run SKILL.md defaults table row and the prose that names the orchestrator defaults, the ralph-refine SKILL.md model row (keep the table's column padding), and the README `--model` flag table row.
- `CLAUDE_CODE_VERSION` in `.devcontainer/devcontainer.json` and `plugins/ralph/skills/ralph-init/templates/devcontainer/devcontainer.json`.
- One live call of the agent CLI with the new model ID, recorded in the task notes.

Out of scope:
- `scripts/shorten-backlog-filenames.py` (`DEFAULT_MODEL = "haiku"`): a deliberately cheap model for slug generation.
- `design/` and `backlog/` files: historical records.
- Test fixtures that pass an explicit `model=` value: they do not exercise the default.
- The `effort` default stays `medium`.
- ralph-init templates: they name no model.

## Files

- `plugins/ralph/skills/ralph-run/scripts/ralph/args.py` (exists): line ~84, `parser.add_argument("--model", default="claude-opus-5-5")`.
- `plugins/ralph/skills/ralph-run/scripts/ralph/refine/args.py` (exists): line ~90, same pattern.
- `plugins/ralph/skills/ralph-run/tests/test_orchestrator_args.py` (exists): line ~78, `assert parsed.model == "claude-opus-5-5"`.
- `plugins/ralph/skills/ralph-run/tests/test_refine_args.py` (exists): line ~150, same assertion.
- `plugins/ralph/skills/ralph-run/SKILL.md` (exists): line ~21 table row and line ~61 prose.
- `plugins/ralph/skills/ralph-refine/SKILL.md` (exists): line ~37 model row.
- `README.md` (exists): line ~160 flag table row.

## Live check

Run the pinned Claude Code CLI with the new ID and record the command, the CLI version and the result in the notes. In the devcontainer:

```bash
claude --version
claude -p --model claude-opus-5-6 "Reply with the single word: ok"
```

A rejection (unknown model, 404, access error) fails the task: stop and record the error instead of changing the default.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 grep -n "default=\"claude-opus-5-6\"" plugins/ralph/skills/ralph-run/scripts/ralph/args.py returns the --model line
- [x] #2 grep -n "default=\"claude-opus-5-6\"" plugins/ralph/skills/ralph-run/scripts/ralph/refine/args.py returns the --model line
- [x] #3 test_orchestrator_args.py and test_refine_args.py assert parsed.model == "claude-opus-5-6"
- [x] #4 The ralph-run SKILL.md defaults table row and prose, the ralph-refine SKILL.md model row and the README --model row all read claude-opus-5-6, and grep -rn "claude-opus-5-5" plugins/ README.md finds no default left
- [x] #5 uv run pytest passes and uv run ruff check . reports no findings
- [x] #6 CLAUDE_CODE_VERSION is "2.1.358" in .devcontainer/devcontainer.json and in plugins/ralph/skills/ralph-init/templates/devcontainer/devcontainer.json
- [x] #7 The devcontainer builds with the new pin and claude --version in it prints 2.1.358
- [x] #8 claude -p --model claude-opus-5-6 in the rebuilt, logged-in devcontainer returns a reply without an unrecognized_model line; the notes record the command, version and reply
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Live check FAILED, so the default was not changed (per the task's Live check rule). Pinned CLI: `claude --version` = 2.1.283 (Claude Code), matching CLAUDE_CODE_VERSION in .devcontainer/devcontainer.json. Command: `claude -p --model claude-opus-5-6 "Reply with the single word: ok"` printed `[claude-code:unrecognized_model] {"model":"claude-opus-5-6","query_source":"sdk"}`, then `Not logged in · Please run /login`, exit 1. Control runs on the same CLI: claude-opus-5-5 and claude-sonnet-5 gave no unrecognized_model line (only Not logged in); bogus-model-xyz gave the same unrecognized_model line as claude-opus-5-6. So CLI 2.1.283 treats claude-opus-5-6 like an unknown ID. The live models overview (fetched 2026-12-27) does list claude-opus-5-6 as API ID and alias, so the ID is real but the pinned CLI predates it. The container CLI is also not logged in, so AC #5 (a reply) cannot be met in this container regardless. Tried installing the latest CLI (npm view = 2.1.358) into /tmp to compare; npm install hung with no output and was killed. Follow-up: bump CLAUDE_CODE_VERSION to a release that recognizes claude-opus-5-6 (2.1.358 or later; confirm it), then rerun the live check from an authenticated session and continue this task. No code changed and no branch created.

Scope change (user, 2026-12-27): also raise CLAUDE_CODE_VERSION from 2.1.283 to 2.1.352, because 2.1.283 reports claude-opus-5-6 as unrecognized_model. Existing projects get the pin through ralph-init upgrade, which already rewrites devcontainer.json and never downgrades. Run interactively on the host.
Plan: swap the model ID in 2 argparse defaults, 2 tests and 3 docs; swap the pin in the live and template devcontainer.json; build the image and run the live checks; ruff, pytest; task-reviewer; bump; merge without pushing.

Pin is 2.1.358, not 2.1.352: in the image, 2.1.352 still printed unrecognized_model for claude-opus-5-6 (as for a made-up ID); 2.1.358 did not, and it is the current npm latest. It is a warning, not a rejection: logged-in 2.1.352 on the host did get a reply from claude-opus-5-6.
Live check: rebuilt with `devcontainer up --remove-existing-container`; in the container `claude --version` = 2.1.358 (Claude Code), `backlog --version` = 1.57.4, and `claude -p --model claude-opus-5-6 "Reply with the single word: ok"` printed only `ok`, exit 0.
Checks (host): ruff clean; pytest 1788 passed, 10 skipped.

Commit: `7656450` - task-353: default Ralph and refine to Opus 5.6 and pin Claude Code 2.1.358

Review: APPROVED 7656450cb20b0701b83e4de66f2e1516441cd114

Commit: `72dcd2b` - task-353: bump plugin version to 0.27.2 (patch)

Default model is claude-opus-5-6 and the devcontainer pin is Claude Code 2.1.358.
<!-- SECTION:NOTES:END -->
