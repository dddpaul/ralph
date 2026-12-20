---
id: TASK-349
title: Pin backlog.md in the devcontainer image
status: To Do
assignee: []
created_date: '2026-12-20T08:32:42Z'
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
- [ ] #1 Dockerfile.base installs backlog.md@${BACKLOG_MD_VERSION} from a default-less ARG BACKLOG_MD_VERSION declared above the npm RUN with no RUN in between, adds LABEL dev.ralph.backlog-md-version, refuses a value that is not X.Y.Z, and checks backlog --version against the pin
- [ ] #2 The template devcontainer.json passes "BACKLOG_MD_VERSION": "1.57.4" in build.args
- [ ] #3 A check|patch detector flags an assembled Dockerfile whose npm step installs a bare backlog.md, and its patch output passes the other five detectors; tests cover the pre-pin template for every flavour
- [ ] #4 Every fresh assembly of every flavour passes all six detectors (test)
- [ ] #5 ralph-init SKILL.md documents the pin in Init and runs the detector in U2 (status 'skipped (assembled; unpinned backlog)'), U3, U4 (confirm-only patch, never-downgrade for BACKLOG_MD_VERSION) and U5 (labels), with a test that greps each
- [ ] #6 This repo's .devcontainer/Dockerfile and .devcontainer/devcontainer.json carry the same pin
- [ ] #7 On a host with docker, a build of a fresh assembly with the template build args succeeds and 'docker run --rm <image> backlog --version' prints 1.57.4; the command and output are recorded in the task notes (the devcontainer cannot run docker, so the host runs this AC)
- [ ] #8 uv run ruff check . and uv run pytest pass
<!-- AC:END -->
