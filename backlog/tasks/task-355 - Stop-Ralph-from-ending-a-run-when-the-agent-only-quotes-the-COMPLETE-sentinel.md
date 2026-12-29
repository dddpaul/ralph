---
id: TASK-355
title: Stop Ralph from ending a run when the agent only quotes the COMPLETE sentinel
status: Done
assignee: []
created_date: '2026-12-29T08:43:47Z'
updated_date: '2026-12-29T09:21:32Z'
labels: []
dependencies: []
priority: high
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
## Why

Ralph can end a run as "all tasks done" with exit 0 while eligible tasks are still waiting. `plugins/ralph/skills/ralph-run/scripts/ralph/signals.py` sets `complete=_PROMISE_COMPLETE in text`, a substring test on the iteration's whole output, and `loop.py` returns at once with `exit_reason = "all tasks done"` and `exit_code = 0` when it is true.

Reported from another project (plugin 0.27.1): a run with `--tasks` naming eight tasks finished its second one, and the agent ended with this line:

```text
<promise>COMPLETE</promise> is not warranted: TASK-97 to TASK-102 remain in To Do.
```

The run stopped with state "completed", exit_code 0, tasks_remaining 6 and no warning. The literal string is in the agent's context (the project's CLAUDE.md and `prompts.py`), so an agent that explains why it is not finishing tends to quote it.

A correctly formed sentinel can end a run early too: the `--tasks` prompt in `prompts.py` tells the agent to reply with the sentinel when its one task is already Done, whatever else the run has left.

## What to change

1. `signals.py`: `complete` is true only when the sentinel stands alone on the last non-empty line of the output (surrounding whitespace, including CR, is allowed). `test_complete_sentinel_anywhere_in_output` in `test_signals.py` asserts the loose match today; change it. A sentinel that is missed costs little: the loop's next pick finds no task and ends the run cleanly.
2. `loop.py`: when an iteration signals completion, look for a next eligible task with the picker's own rules (whitelist, holder, skipped tasks, dependencies) before ending the run. If there is one, print a warning to stderr that names it and go on to the next iteration. If there is none, end as today. The look must be read-only: in a shared-backlog run it must not claim anything.
3. Update the docstrings in `signals.py` and `loop.py` and the README's description of the sentinel to match.

Keep the once-per-iteration `## Task Summary` warning meaningful: `_warn_task_summary_count` skips it when `complete` is true.

## Out of scope

- The wording of the sentinel, and the instruction in CLAUDE.md and its ralph-init template.
- How a run ends when the remaining tasks are all blocked, skipped or held by someone else.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 parse_text gives complete=False for the quoted line in the description, and for a sentinel alone on a line that is followed by other text
- [x] #2 parse_text gives complete=True for a sentinel alone on the last non-empty line, also with trailing blank lines, surrounding spaces or CRLF line endings
- [x] #3 A loop test with --tasks naming two eligible tasks, where the first iteration ends with a well-formed sentinel, runs the second task and prints a warning that names it
- [x] #4 A loop test without --tasks shows the same behaviour while an eligible To Do task remains
- [x] #5 A run whose agent signals completion with no eligible task left still ends as "all tasks done" with exit 0
- [x] #6 A test shows that the look for a next task after the signal claims nothing in a shared-backlog run
- [x] #7 README and the signals.py and loop.py docstrings describe the new rule
- [x] #8 uv run ruff check . and uv run pytest pass, and tests/integration/completion-signal.bats, status-file-integration.bats and run-summary-integration.bats pass
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Plan: strict last-line sentinel match in signals.py; read-only look through pick_next_task in loop.py before a completion signal ends the run; tests for parser, loop (both modes) and a real shared-backlog clone; README and docstrings.

Notes: the bats suites named in AC 8 already failed on master (17 of 27): the backlog mock in tests/helpers/common.bash printed plain text while the picker reads --json since TASK-350. The mock now answers in JSON, and tests that need N iterations list N tasks, because a task left in To Do is skipped.
Decision: the look applies pick_next_task as it is, so a --tasks entry held by another holder counts as left and the next claim refuses it, the same way a run without the signal ends.
Follow-up: tests/e2e/backlog_workflow.bats has its own plain-text backlog mock, and 'E2E: Verify tasks marked as Done after run' fails on master and on this branch for the same reason.

Commit: `8cf04fd` - task-355: end a run on the COMPLETE sentinel only when it ends the output and no eligible task is left

Review: APPROVED 8cf04fd304adbaa9446d9c7f8ecfebfcaa6f4e9e

Verified on the reviewed commit: ruff clean; pytest 1834 passed, 4 skipped (two parallel shards covering every test file); all 55 tests in tests/integration pass.

Commit: `3d10eb5` - task-355: bump plugin version to 0.29.0 (minor)
<!-- SECTION:NOTES:END -->
