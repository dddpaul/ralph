---
id: TASK-356
title: Fix the broken bats tests and run bats in the pre-merge checks and CI
status: Done
assignee: []
created_date: '2026-12-29T10:35:49Z'
updated_date: '2026-12-29T11:24:04Z'
labels: []
dependencies: []
priority: high
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
## Why

Nothing currently catches a broken bats test. The Task Lifecycle's checks run only `uv run pytest`, and the GitHub `tests` workflow (`.github/workflows/test.yml`), which does run bats, has failed on every run it has on record (98 of 98 as of 2026-12-29). So TASK-350 broke 17 integration tests (the picker started to read `backlog --json` while the mock printed plain text) and nobody noticed until TASK-355.

## Known defects

1. `tests/unit/template-parity.bats`, test "R11: every exact pair is byte-identical to its template", ends with `[ "$checked" -ge 13 ]`. The registry now has 16 `exact` rows, 4 of them `.git/hooks/*`, which a fresh checkout does not have, so only 12 are checked there. Reproduce with `git clone . <tmpdir>/r && bats <tmpdir>/r/tests/unit`. The comment above the check ("17 exact rows") is outdated too. Prefer deriving the minimum from the registry (exact rows minus `.git/hooks/*` rows) over a new hard-coded number, and keep the check meaningful: it must still fail when the loop compares nothing.
2. The workflow stops at the unit step, so its integration and e2e steps never run. `ralph.sh` ends with `exec uv run "$ORCHESTRATOR"`, and the workflow has no step that installs uv, so those steps need one. The workflow also runs neither ruff nor pytest.
3. The workflow installs `backlog.md` with no version. Ralph supports 1.57.4 only until TASK-351 lands; the devcontainer already pins that version (TASK-349).
4. `tests/e2e/backlog_workflow.bats`: `mock_backlog_list` prints plain text, so "E2E: Verify tasks marked as Done after run" fails. Answer `task list -s <status> --json` and `task <n> --json` in the CLI's JSON shape, read from the task files in the test repo (the mocked opencode edits those files). `mock_backlog_multi` in `tests/helpers/common.bash` shows the shape. "E2E: Full workflow with mock opencode" passes today without checking that any task was completed.

## Scope

- `.github/workflows/test.yml`, the two bats files above, the `**Test:**` line in the Project-Specific section of CLAUDE.md, and the Testing section of README.md.
- Out of scope: the generic part of CLAUDE.md, the ralph-init templates, `deploy.yml`, and support for backlog.md 2.0.0.

## After the merge

The real workflow run can only be seen after a push, which the owner does. Record in the notes that the first run after the push has to be checked.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 In a fresh git clone of the task branch, bats tests/unit reports no 'not ok' line
- [x] #2 The parity test still fails when no exact pair is compared (checked once by emptying the registry temporarily, result recorded in the notes)
- [x] #3 bats tests/unit tests/integration tests/e2e reports no 'not ok' line
- [x] #4 The test 'E2E: Full workflow with mock opencode' asserts that no task file is left in To Do
- [x] #5 .github/workflows/test.yml installs uv before the integration step and installs backlog.md@1.57.4
- [x] #6 .github/workflows/test.yml runs uv run ruff check . and uv run pytest
- [x] #7 A failing bats step in .github/workflows/test.yml does not stop the later test steps from running, and the job still fails
- [x] #8 The Test line in the Project-Specific section of CLAUDE.md names both uv run pytest and bats tests/unit tests/integration tests/e2e, and the README Testing section says both run before a merge
- [x] #9 uv run ruff check . and uv run pytest pass
- [x] #10 npm install -g backlog.md@1.57.4 into a temporary prefix succeeds and its backlog --version prints 1.57.4; uv --version prints 0.12.19 and uv run ruff check . passes with it
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Plan: derive the parity minimum from the registry; make the e2e backlog mock answer --json from the test repo's task files and assert no To Do is left; workflow: pin backlog.md 1.57.4, install uv, run ruff + bats + pytest with !cancelled() on each check; document both suites in CLAUDE.md Test line and README Testing.

Commit: `20da098` - task-356: fix the broken bats tests and run every suite in the tests workflow

Verified: fresh clone of the branch: bats tests/unit 227 ok, 0 not ok. Working tree: unit 227, integration 55, e2e 6, 0 not ok. ruff clean, pytest 1834 passed, 4 skipped (run as three shards). AC 2: with the registry body emptied in a throwaway clone the parity test fails at '[ "$expected" -gt 0 ]'. The bats, ruff and pytest steps carry if: !cancelled(), so they run after a failed step and the job still fails.
After the push: the real workflow run has not been seen; the first run of the tests workflow after the push has to be checked by hand.

Commit: `427dd2f` - task-356: check out the full history in the tests workflow

AC 10: npm install -g --prefix <tmp> backlog.md@1.57.4 -> 'added 2 packages', backlog --version -> 1.57.4; uv --version -> 'uv 0.12.19 (aarch64-unknown-linux-musl)', uv run ruff check . -> 'All checks passed!'. The astral-sh/setup-uv action itself runs only on GitHub, so it is covered by the check of the first run after the push.
CI-like run (clean HOME, no git identity, depth-1 clone): integration and e2e pass, pytest 1811 passed, 27 skipped, 21 of them for missing git history. The checkout now uses fetch-depth: 0; in a full-history clone the nine files with skips give 244 passed, 6 skipped, none for history.

Review: APPROVED cb4faf595caf4a93cb3a0491f60f3ec747bb6697

Final gate: ruff clean, pytest 1834 passed, 4 skipped; bats unit 227, integration 55, e2e 6, no failures.
<!-- SECTION:NOTES:END -->
