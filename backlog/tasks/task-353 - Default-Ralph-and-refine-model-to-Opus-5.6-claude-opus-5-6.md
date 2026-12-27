---
id: TASK-353
title: Default Ralph and refine model to Opus 5.6 (claude-opus-5-6)
status: To Do
assignee: []
created_date: '2026-12-27T13:07:37Z'
labels: []
dependencies: []
priority: medium
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
## Why

The user asked for Claude Opus 5.6 as Ralph's default model. Anthropic's models overview (https://platform.claude.com/docs/en/about-claude/models/overview, checked 2026-12-27) lists Claude Opus 5.6 with API ID and alias `claude-opus-5-6`, 1M context, 128K output, $4 / $20 per MTok (the same price as Opus 5.5), adaptive thinking always on, default effort `medium`, and recommends it as the starting model for most workloads. Ralph and the refine loop still default to `claude-opus-5-5`.

This is the TASK-243 change one model forward: Ralph only forwards `--model <id>` to the agent CLI and sends no thinking, effort or sampling request parameters itself, so it is a string swap plus one live check.

## Scope

In scope:
- The orchestrator's `--model` argparse default becomes `claude-opus-5-6`.
- The refine loop's `--model` argparse default becomes `claude-opus-5-6`.
- The two tests that assert the default string.
- The docs that publish the default: the ralph-run SKILL.md defaults table row and the prose that names the orchestrator defaults, the ralph-refine SKILL.md model row (keep the table's column padding), and the README `--model` flag table row.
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
- [ ] #1 grep -n "default=\"claude-opus-5-6\"" plugins/ralph/skills/ralph-run/scripts/ralph/args.py returns the --model line
- [ ] #2 grep -n "default=\"claude-opus-5-6\"" plugins/ralph/skills/ralph-run/scripts/ralph/refine/args.py returns the --model line
- [ ] #3 test_orchestrator_args.py and test_refine_args.py assert parsed.model == "claude-opus-5-6"
- [ ] #4 The ralph-run SKILL.md defaults table row and prose, the ralph-refine SKILL.md model row and the README --model row all read claude-opus-5-6, and grep -rn "claude-opus-5-5" plugins/ README.md finds no default left
- [ ] #5 claude -p --model claude-opus-5-6 run with the pinned Claude Code CLI returns a reply, and the notes record the command, the CLI version and the reply
- [ ] #6 uv run pytest passes and uv run ruff check . reports no findings
<!-- AC:END -->
