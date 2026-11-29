---
id: TASK-347
title: Move the devcontainer base image to a Node version Claude Code supports
status: To Do
assignee: []
created_date: '2026-11-29T09:42:29Z'
updated_date: '2026-11-29T09:50:37Z'
labels: []
dependencies: []
priority: medium
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
## Why

The devcontainer template builds on `FROM node:20`, while the Claude Code version the template itself pins (`CLAUDE_CODE_VERSION` 2.1.283 in `devcontainer.json`) declares `engines.node >=22.0.0`. Every image build now warns, and the CLI runs on a Node it does not support; Node 20 also reached end of life on 2026-04-30, so the base no longer gets security fixes. Observed in a downstream project after upgrading to plugin 0.25.14 — the npm step of `devcontainer build --workspace-folder .` printed:

```text
npm warn EBADENGINE Unsupported engine {
npm warn EBADENGINE   package: '@anthropic-ai/claude-code@2.1.283',
npm warn EBADENGINE   required: { node: '>=22.0.0' },
npm warn EBADENGINE   current: { node: 'v20.20.2', npm: '10.8.2' }
npm warn EBADENGINE }
```

The build still succeeded and `claude --version` passed, so nothing is broken yet, but the next Claude Code release that relies on Node 22 APIs would break every Ralph container at once.

## Scope

In scope:
- Move the base in `Dockerfile.base` to Node 22 (or a newer LTS) with the Debian suite named explicitly in the tag (for example `node:22-bookworm` or `node:22-trixie`), so the suite does not move under projects when the image's default suite changes. Whatever suite is chosen, the language fragments must still pass `stale-runtime-copy.sh check`, and the apt packages of every fragment (docs: libreoffice-impress-nogui, poppler-utils, pandoc, build-essential) must still install.
- Update every place in `plugins/ralph/skills/ralph-init/SKILL.md` and the tests that describes or pins the base as `node:20` / bookworm, where it describes the current template (historical notes about older layouts may stay).
- Upgrade path for existing projects: `.devcontainer/Dockerfile` is assembled and skipped by the U2 table, so a project upgraded with ralph-init keeps `FROM node:20`. Give upgrade mode a check for an outdated base (and, in the same confirm-only shape as the existing Dockerfile patches, an offered in-place patch or an explicit by-hand instruction), so the change reaches existing projects instead of only fresh scaffolds.

Out of scope:
- Bumping the `CLAUDE_CODE_VERSION` or `UV_VERSION` pins.
- Any change to language fragments beyond what the base move requires.
- The downstream project where this was observed (it upgrades through ralph-init once this ships).

## Files

- `plugins/ralph/skills/ralph-init/templates/devcontainer/Dockerfile.base` (exists) — `FROM node:20` on line 22
- `plugins/ralph/skills/ralph-init/templates/devcontainer/lang/` (exists) — the four language fragments the base is assembled with
- `plugins/ralph/skills/ralph-init/scripts/stale-runtime-copy.sh` (exists) — compares Debian suites of the base and copied runtime stages; must keep passing for the new base
- `plugins/ralph/skills/ralph-init/SKILL.md` (exists) — Init "Claude Code version pin" note and Upgrade U2/U3/U4/U5 Dockerfile sections
- `tests/python/test_upgrade_stale_runtime_copy.py`, `tests/python/test_upgrade_floating_uv_copy.py`, `tests/python/test_devcontainer_python_runtime.py` (exist) — use `FROM node:20` in fixtures; update only where they assert the shipped template
- `plugins/ralph/skills/ralph-init/scripts/<outdated-node-base check>` (to-create, if the upgrade path is a script like the other Dockerfile checks)

## Source

Source: /Users/paul/Private/Alfa/Projects/enterprise@b6776f91883e
Source design doc (read-only context, do NOT modify): none — observed in TASK-163 of the source project (Ralph upgrade to plugin 0.25.14, image rebuilt with devcontainer build).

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
- [ ] #1 grep -n '^FROM node:' plugins/ralph/skills/ralph-init/templates/devcontainer/Dockerfile.base shows a Node 22 or newer tag that names its Debian suite, and no FROM node:20 remains in Dockerfile.base
- [ ] #2 For each language fragment (node, python, go, docs) the Dockerfile assembled from Dockerfile.base passes stale-runtime-copy.sh check, floating-uv-copy.sh check, early-claude-arg.sh check and broad-sudoers-chown.sh check
- [ ] #3 docker build of the assembled docs Dockerfile with --build-arg CLAUDE_CODE_VERSION and --build-arg UV_VERSION taken from templates/devcontainer/devcontainer.json exits 0 and its npm step prints no EBADENGINE line; the command and its result are recorded in the task notes
- [ ] #4 In that built image node --version reports v22 or newer, claude --version matches CLAUDE_CODE_VERSION, uv --version matches UV_VERSION and python3 -c '' exits 0; outputs recorded in the task notes
- [ ] #5 Upgrade mode reports a project Dockerfile that still says FROM node:20 as an outdated base in U2/U3 and offers a confirm-only patch or names the by-hand fix in U5, covered by a test under tests/python/
- [ ] #6 SKILL.md no longer describes the current template base as node:20, and uv run ruff check . and uv run pytest pass
- [ ] #7 grep -n '^FROM node:' plugins/ralph/skills/ralph-init/templates/devcontainer/Dockerfile.base prints exactly FROM node:24-bookworm
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Owner decision (2026-11-29): the base is node:24-bookworm (Node 24 is supported until 2028-04-30, Node 22 only until 2027-04-30; bookworm keeps the apt package set projects install today). The upgrade check/patch moves a project's base to the same tag. AC #3 and #4 need docker build, which the Ralph devcontainer cannot run: leave them unchecked, do not mark the task Done or merge, and write the exact host build steps in the notes (as TASK-272 did); the host runs them, then Done + Merge step 6.
<!-- SECTION:NOTES:END -->
