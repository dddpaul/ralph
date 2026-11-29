---
id: TASK-347
title: Move the devcontainer base image to a Node version Claude Code supports
status: Done
assignee: []
created_date: '2026-11-29T09:42:29Z'
updated_date: '2026-11-29T11:34:42Z'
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
- [x] #1 grep -n '^FROM node:' plugins/ralph/skills/ralph-init/templates/devcontainer/Dockerfile.base shows a Node 22 or newer tag that names its Debian suite, and no FROM node:20 remains in Dockerfile.base
- [x] #2 For each language fragment (node, python, go, docs) the Dockerfile assembled from Dockerfile.base passes stale-runtime-copy.sh check, floating-uv-copy.sh check, early-claude-arg.sh check and broad-sudoers-chown.sh check
- [x] #3 docker build of the assembled docs Dockerfile with --build-arg CLAUDE_CODE_VERSION and --build-arg UV_VERSION taken from templates/devcontainer/devcontainer.json exits 0 and its npm step prints no EBADENGINE line; the command and its result are recorded in the task notes
- [x] #4 In that built image node --version reports v22 or newer, claude --version matches CLAUDE_CODE_VERSION, uv --version matches UV_VERSION and python3 -c '' exits 0; outputs recorded in the task notes
- [x] #5 Upgrade mode reports a project Dockerfile that still says FROM node:20 as an outdated base in U2/U3 and offers a confirm-only patch or names the by-hand fix in U5, covered by a test under tests/python/
- [x] #6 SKILL.md no longer describes the current template base as node:20, and uv run ruff check . and uv run pytest pass
- [x] #7 grep -n '^FROM node:' plugins/ralph/skills/ralph-init/templates/devcontainer/Dockerfile.base prints exactly FROM node:24-bookworm
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Owner decision (2026-11-29): the base is node:24-bookworm (Node 24 is supported until 2028-04-30, Node 22 only until 2027-04-30; bookworm keeps the apt package set projects install today). The upgrade check/patch moves a project's base to the same tag. AC #3 and #4 need docker build, which the Ralph devcontainer cannot run: leave them unchecked, do not mark the task Done or merge, and write the exact host build steps in the notes (as TASK-272 did); the host runs them, then Done + Merge step 6.

Plan: Dockerfile.base FROM node:24-bookworm; new scripts/outdated-node-base.sh check|patch (last FROM is node:<major> below the shipped major -> outdated; patch swaps in the shipped ref keeping flags/AS; exit 3 on a suffix other than the shipped suite); SKILL.md Init 'Node base' note, U2 fifth check + status, U3 bullet and pending-work list, U4 'Outdated Node base on upgrade' offer (re-runs stale-runtime-copy check on the patched file), U5 labels and join order; tests/python/test_upgrade_outdated_node_base.py; fix the one stale-runtime test that rewrote node:20 to node:20-bookworm.

Commit: `1117314` - task-347: move the devcontainer base to node:24-bookworm and offer the move on upgrade

Commit: `d174ccb` - task-347: word the U2 outdated-base check against the shipped major

Host build steps for AC #3/#4 (the Ralph devcontainer cannot run docker build). From the repo root on the task-347 branch, in bash:

D=plugins/ralph/skills/ralph-init/templates/devcontainer
mkdir -p /tmp/t347 && cp $D/init-firewall.sh /tmp/t347/
awk -v s="$D/lang/Dockerfile.lang.docs" -v i="$D/lang/Dockerfile.install.docs" '/^\{\{LANGUAGE_STAGE\}\}$/{while((getline l<s)>0)print l;next} /^\{\{LANGUAGE_INSTALL\}\}$/{while((getline l<i)>0)print l;next} {print}' $D/Dockerfile.base > /tmp/t347/Dockerfile
CC=$(sed -n 's/.*"CLAUDE_CODE_VERSION": "\(.*\)".*/\1/p' $D/devcontainer.json)   # 2.1.283
UV=$(sed -n 's/.*"UV_VERSION": "\(.*\)".*/\1/p' $D/devcontainer.json)            # 0.12.19
docker build --progress=plain --build-arg CLAUDE_CODE_VERSION=$CC --build-arg UV_VERSION=$UV -t ralph-t347-docs /tmp/t347 2>&1 | tee /tmp/t347/build.log; echo "build exit=${PIPESTATUS[0]}"   # AC #3: expect 0
grep -c EBADENGINE /tmp/t347/build.log   # AC #3: expect 0
docker run --rm ralph-t347-docs sh -c 'node --version; claude --version; uv --version; python3 -c "" && echo python3-ok'   # AC #4: v24.x, 2.1.283, uv 0.12.19, python3-ok

The assembly was dry-run in the container: the assembled docs Dockerfile has no placeholders left, its last FROM is node:24-bookworm, and all five upgrade detectors exit 0 on it. Record the outputs here, check AC #3/#4, then Done + Merge step 6 (bump-version --auto, merge --no-ff, --tag).

Follow-up: this repo's own live .devcontainer/Dockerfile still says FROM node:20 (line 28). It was left alone on purpose because the task scope is the template and the upgrade path, and changing it means rebuilding the container this runs in. Move it with outdated-node-base.sh patch .devcontainer/Dockerfile (or by hand to node:24-bookworm) and rebuild on the host.

Review: APPROVED d174ccb083e5adedb400b37f527b6d62c5b7e20d

Status: AC #1, #2, #5, #6, #7 checked. AC #3/#4 are waiting on the host docker build above. Task left In Progress, not merged, per the owner decision. Merge blocker carried over from TASK-346: master's unpushed owner commit 0d6ed47 'Add task-346 and task-347' has no task-N: prefix, which trips R-INFRA-6 before any push.

Rebased onto 7af773f (master after the TASK-346 merge, v0.25.15; master's task-file commit 0d6ed47 was reworded to beab5cd to carry the task-346: prefix). Old -> new SHAs: d174ccb -> 2601fb0, 66ee561 -> 7384094. The template inputs of the host build below are byte-identical on the rebased branch.

Host build for AC #3/#4 (macOS, Docker buildx, aarch64), run from the steps above with the files from the task-347 branch assembled into a scratch context: docker build --progress=plain --build-arg CLAUDE_CODE_VERSION=2.1.283 --build-arg UV_VERSION=0.12.19 -t ralph-t347-docs <ctx> -> build exit=0; grep -c EBADENGINE build.log -> 0. The npm step printed no engine warning. It printed 'npm warn install-scripts 1 package has install scripts not yet covered by allowScripts: @anthropic-ai/claude-code@2.1.283 (postinstall: node install.cjs)'. That is npm 11's allowScripts notice, not an engine warning, and the install is complete: bin/claude.exe is the native ELF aarch64 binary, hard-linked (link count 2) from the claude-code-linux-arm64 optional package, not the placeholder stub. The only other build warning is the pre-existing InvalidDefaultArgInFrom on the uv-bin stage (UV_VERSION has no default; it is always passed).
docker run --rm ralph-t347-docs sh -c 'node --version; claude --version; uv --version; python3 -c "" && echo python3-ok' -> node v24.22.3 (npm 11.19.1); claude 2.1.283 (Claude Code); uv 0.12.19 (aarch64-unknown-linux-musl); python3-ok.

Commit: `728c85f` - task-347: tie the EBADENGINE warning to a Node major below 22 and name the devcontainer.json fix

Review at a671e36: CHANGES REQUESTED. B1: the detector flags any major below the shipped 24, but U3, the U4 prompt and the U5 gloss said every flagged base means EBADENGINE and an unsupported Node, which is false for node:22/23 (Claude Code declares engines.node >=22.0.0). Reworded all three to 'older than the shipped node:24-bookworm; below Node 22 also EBADENGINE / unsupported Node', pinned by test_skill_md_ties_ebadengine_to_a_major_below_22. M1: 'If the project already applied this fix by hand' now names 'the devcontainer.json fix above', since the new Node offer sits right before it. M2: pre_347_base() skips with a message when 4d58917 is not in the clone, like the sibling early-claude-arg test. M3: the missing rebase mapping is 1117314 -> ed906b0. Full suite on a671e36: ruff clean; pytest 1651 passed, 9 skipped, 3 failed inside the macOS sandbox only.

Commit: `7e43f5f` - task-347: point the by-hand base fix at the shipped Node major

Review at d527b5e: CHANGES REQUESTED, B1 (R12): U4 step 2's by-hand fix allowed 'another Node 22+ tag', but U2 flags any major below the shipped 24, so a 22/23 tag stays 'outdated node base, patch by hand' on every later run. It now says 'another tag of Node 24 or newer, the shipped major', and that a 22/23 tag clears EBADENGINE but U2 keeps reporting it; pinned in test_skill_md_ties_ebadengine_to_a_major_below_22. Full suite on d527b5e: ruff clean; pytest 1652 passed, 9 skipped, 3 failed inside the macOS sandbox only.

Review: APPROVED 76696ace78ad854dcc8332711eec61421dee5afa

Final gate on 76696ac: uv run ruff check . -> All checks passed; uv run pytest -q -> 1652 passed, 9 skipped, 3 failed inside the macOS sandbox only; the three sandbox-bound IDs outside the sandbox -> 3 passed. AC #3/#4 from the host build recorded above (inputs unchanged since). Review at 76696ac APPROVED, score 9; its minor note (also ask for outdated-node-base.sh check after a by-hand fix) is optional and not taken. Follow-up (not done here): this repo's own .devcontainer/Dockerfile still says FROM node:20, and backlog/docs/doc-1 says 'Base node:20' to match; moving it needs a rebuild of the container Ralph runs in.

Commit: `825186f` - task-347: bump plugin version to 0.26.0 (minor)
<!-- SECTION:NOTES:END -->
