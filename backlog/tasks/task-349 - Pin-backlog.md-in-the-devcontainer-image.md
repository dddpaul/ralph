---
id: TASK-349
title: Pin backlog.md in the devcontainer image
status: Done
assignee: []
created_date: '2026-12-20T08:32:42Z'
updated_date: '2026-12-20T09:51:29Z'
labels: []
dependencies: []
priority: high
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
## Why

The devcontainer installs `backlog.md` with no version: the npm step in `plugins/ralph/skills/ralph-init/templates/devcontainer/Dockerfile.base` runs `npm install -g @anthropic-ai/claude-code@${CLAUDE_CODE_VERSION} backlog.md`. Docker caches that layer, so today's images still carry 1.57.4, but the next build that re-runs the step (a `CLAUDE_CODE_VERSION` bump, any edit to that `RUN` line such as TASK-348, or `--no-cache`) installs backlog.md 2.0.0. Ralph 0.26 does not support 2.0.0 yet: it joins `Status`, `Assignee` and `Priority` into one line of `task view --plain`, refuses `task edit -a ""`, wants `--take-over` to replace an assignee, dropped `backlog init --agent-instructions`, and writes AGENTS.md on every command. Inside the container that means every Ralph iteration's `backlog` calls run on a version Ralph was not built for. Pin backlog.md the same way Claude Code is pinned, so the version only moves when the template says so. TASK-351 adds 2.0.0 support and lifts the pin.

## Design (follow the CLAUDE_CODE_VERSION pattern)

- `devcontainer.json` passes `"BACKLOG_MD_VERSION": "1.57.4"` in `build.args`, next to `CLAUDE_CODE_VERSION`.
- `Dockerfile.base` declares a default-less `ARG BACKLOG_MD_VERSION` in the block right above the npm `RUN`, next to `ARG CLAUDE_CODE_VERSION`, with no `RUN` between the ARGs, the `LABEL`s and the npm `RUN` (a changed ARG misses the cache for every RUN after its declaration). Add `LABEL dev.ralph.backlog-md-version="${BACKLOG_MD_VERSION}"`.
- The npm `RUN` refuses a value that is not a concrete `X.Y.Z` (the same guard as `CLAUDE_CODE_VERSION`), installs `backlog.md@${BACKLOG_MD_VERSION}`, and checks `backlog --version` against it.

```dockerfile
ARG CLAUDE_CODE_VERSION
ARG BACKLOG_MD_VERSION
LABEL dev.ralph.claude-code-version="${CLAUDE_CODE_VERSION}"
LABEL dev.ralph.backlog-md-version="${BACKLOG_MD_VERSION}"
RUN { echo "${CLAUDE_CODE_VERSION}" | grep -Eqx '[0-9]+\.[0-9]+\.[0-9]+' \
    || { echo "CLAUDE_CODE_VERSION must be a concrete X.Y.Z, got '${CLAUDE_CODE_VERSION}'" >&2; exit 1; }; } \
  && { echo "${BACKLOG_MD_VERSION}" | grep -Eqx '[0-9]+\.[0-9]+\.[0-9]+' \
    || { echo "BACKLOG_MD_VERSION must be a concrete X.Y.Z, got '${BACKLOG_MD_VERSION}'" >&2; exit 1; }; } \
  && npm install -g @anthropic-ai/claude-code@${CLAUDE_CODE_VERSION} backlog.md@${BACKLOG_MD_VERSION} \
  && claude --version | grep -qF "${CLAUDE_CODE_VERSION}" \
  && backlog --version | grep -qxF "${BACKLOG_MD_VERSION}"
```

Upgrade parity: `ralph upgrade` never re-assembles `.devcontainer/Dockerfile`, so existing projects keep the bare `backlog.md`. Add a sixth detector beside the five in `plugins/ralph/skills/ralph-init/scripts/` (same check|patch interface and exit codes as `outdated-node-base.sh`), named:

```text
plugins/ralph/skills/ralph-init/scripts/unpinned-backlog.sh
```

U2 runs it as a sixth independent check (status `skipped (assembled; unpinned backlog)`, joined after `node base`), U3 explains it, U4 offers the confirm-only patch (ARG, LABEL, guard, pinned install, version check), and U5 lists `backlog pinned`, `unpinned backlog, user declined` and `unpinned backlog, patch by hand`. U4's `devcontainer.json` rewrite applies the never-downgrade rule to `BACKLOG_MD_VERSION` too.

This repo's own `.devcontainer/Dockerfile` and `.devcontainer/devcontainer.json` get the same pin. The next Ralph launch then needs `rebuild=true`.

## Out of scope

Supporting backlog.md 2.0.0 (TASK-351). TASK-348's `--allow-scripts` change to the same npm step: land this task first, or rebase TASK-348 onto it.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Dockerfile.base installs backlog.md@${BACKLOG_MD_VERSION} from a default-less ARG BACKLOG_MD_VERSION declared above the npm RUN with no RUN in between, adds LABEL dev.ralph.backlog-md-version, refuses a value that is not X.Y.Z, and checks backlog --version against the pin
- [x] #2 The template devcontainer.json passes "BACKLOG_MD_VERSION": "1.57.4" in build.args
- [x] #3 A check|patch detector flags an assembled Dockerfile whose npm step installs a bare backlog.md, and its patch output passes the other five detectors; tests cover the pre-pin template for every flavour
- [x] #4 Every fresh assembly of every flavour passes all six detectors (test)
- [x] #5 ralph-init SKILL.md documents the pin in Init and runs the detector in U2 (status 'skipped (assembled; unpinned backlog)'), U3, U4 (confirm-only patch, never-downgrade for BACKLOG_MD_VERSION) and U5 (labels), with a test that greps each
- [x] #6 This repo's .devcontainer/Dockerfile and .devcontainer/devcontainer.json carry the same pin
- [x] #7 On a host with docker, a build of a fresh assembly with the template build args succeeds and 'docker run --rm <image> backlog --version' prints 1.57.4; the command and output are recorded in the task notes (the devcontainer cannot run docker, so the host runs this AC)
- [x] #8 uv run ruff check . and uv run pytest pass
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Plan: pin backlog.md via a default-less ARG BACKLOG_MD_VERSION next to ARG CLAUDE_CODE_VERSION in Dockerfile.base (LABEL, X.Y.Z guard, pinned install, backlog --version check); BACKLOG_MD_VERSION=1.57.4 in template + live devcontainer.json; new scripts/unpinned-backlog.sh check|patch (final-stage npm RUN with a bare backlog.md; patch inserts ARG/LABEL next to the Claude ones, the guard before the npm line, the version check at the end); SKILL.md Init note + U2/U3/U4/U5; tests in tests/python/test_upgrade_unpinned_backlog.py; extend the five-detector lists in sibling tests to six. The Claude block comment stays as is, so patching the pre-pin assembly reproduces the fresh one byte for byte.

Commit: `b0cce11` - task-349: pin backlog.md in the devcontainer image and offer the pin on upgrade

AC #8: uv run ruff check . -> All checks passed; uv run pytest -> 1722 passed, 4 skipped.

AC #7 DEFERRED to the host (reason: the devcontainer has no docker). The task is NOT mergeable and stays In Progress until a human runs the command below and records the output here (R-CORE-6). Partial evidence from the container, outside docker: the guard plus `NPM_CONFIG_PREFIX=/tmp/blpin npm install -g backlog.md@1.57.4` exited 0, `backlog --version` printed `1.57.4`, and `backlog --version | grep -qxF 1.57.4` exited 0. A fresh node assembly built by the snippet below passes all six detectors (each check exits 0).
Host command (run from the repo root on branch task-349):
  T=plugins/ralph/skills/ralph-init/templates/devcontainer; d=$(mktemp -d)
  python3 - "$T" "$d" <<'PY'
  import sys, pathlib; t, d = map(pathlib.Path, sys.argv[1:])
  b = (t/'Dockerfile.base').read_text()
  b = b.replace('{{LANGUAGE_STAGE}}', (t/'lang/Dockerfile.lang.node').read_text()).replace('{{LANGUAGE_INSTALL}}', (t/'lang/Dockerfile.install.node').read_text())
  (d/'Dockerfile').write_text(b)
  PY
  cp "$T/init-firewall.sh" "$d/"
  docker build -t ralph-backlog-pin --build-arg TZ=UTC --build-arg CLAUDE_CODE_VERSION=2.1.283 --build-arg BACKLOG_MD_VERSION=1.57.4 --build-arg UV_VERSION=0.12.19 --build-arg ZSH_IN_DOCKER_VERSION=1.2.0 "$d"
  docker run --rm ralph-backlog-pin backlog --version   # expect: 1.57.4
Then: backlog task edit 349 --check-ac 7 --append-notes "AC #7: <command> -> <output>", and finish the merge (bump-version --auto, merge --no-ff, --tag). The next Ralph launch needs rebuild=true.

Follow-up: the live .devcontainer/Dockerfile still builds FROM node:20 (outdated-node-base.sh flags it). That predates this task; it needs a separate task for the live repo base.

Review: APPROVED 7b850e870fe346d39d32640e63ac253ca14c42d9 (task-reviewer; AC #7 deferred to host — not Done, not merged until the host result is recorded)

AC #7 (host run): fresh node assembly of the task-349 templates (unchanged by the rebase onto 834be7a); docker build --build-arg TZ=UTC --build-arg CLAUDE_CODE_VERSION=2.1.283 --build-arg BACKLOG_MD_VERSION=1.57.4 --build-arg UV_VERSION=0.12.19 --build-arg ZSH_IN_DOCKER_VERSION=1.2.0 -> exit 0; docker run --rm <image> backlog --version -> 1.57.4; image label dev.ralph.backlog-md-version -> 1.57.4. The npm step still prints the install-scripts notice for @anthropic-ai/claude-code (TASK-348).

Rebased onto master 834be7a (TASK-350): b0cce11 -> 9df1f29, 7b850e8 -> cfbb168, 478eb0c -> 40774e7. The review below replaces the one recorded at 7b850e8.

Commit: `b2809eb` - task-349: keep the backlog.md pin out of the Claude Code version-pin patch

Review fix (CHANGES REQUESTED at 9a432a4): U4's Claude Code version-pin patch told the agent to write the Dockerfile.base npm RUN, which now carries the backlog.md pin, while listing only the Claude ARG and LABEL, so a patched Dockerfile could reference ${BACKLOG_MD_VERSION} with no ARG and fail every build. The version-pin patch now writes only the Claude parts and leaves backlog.md alone; the 'Unpinned backlog.md on upgrade' offer is the only place the backlog pin is written on upgrade (its old step 1 is gone, steps renumbered 1-5). New test: test_skill_md_version_pin_patch_leaves_backlog_to_its_own_offer.

Review: APPROVED 9ab123ba92c43426beb0fa001c81723a4f9ecb64 (task-reviewer, after the rebase onto 834be7a and the U4 fix; replaces the pre-rebase verdict at 7b850e8)

AC #8 on 9ab123b, outside the sandbox: uv run ruff check . -> All checks passed; uv run pytest -> 1751 passed, 10 skipped. Minor review finding left as is: the 'Outdated Node base' offer and the new backlog offer both say they run 'last among them' (SKILL.md U4); reads correctly as 'after the patches above'.

Commit: `4f4045c` - task-349: bump plugin version to 0.27.0 (minor)
<!-- SECTION:NOTES:END -->
