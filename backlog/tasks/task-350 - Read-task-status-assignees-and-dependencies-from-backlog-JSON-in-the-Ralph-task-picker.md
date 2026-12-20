---
id: TASK-350
title: >-
  Read task status, assignees and dependencies from backlog JSON in the Ralph
  task picker
status: Done
assignee: []
created_date: '2026-12-20T08:32:58Z'
updated_date: '2026-12-20T09:21:27Z'
labels: []
dependencies: []
priority: high
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
## Why

`plugins/ralph/skills/ralph-run/scripts/ralph/tasks.py` reads each task through `backlog task <id> --plain` and parses it with three regexes: `^Status:`, `^Dependencies:` and `^Assignee:`. No current backlog.md prints a `Dependencies:` line. 1.57.4 and 2.0.0 both print a "Dependency Graph" block instead:

```text
Dependency Graph:
--------------------------------------------------
Depends on (1 direct, 1 total):
└─ TASK-1 - Base task [completed]
```

So `_parse_dependencies` always returns `()` and `pick_next_task` runs a To Do task whose dependency is still In Progress. Checked with 1.57.4: with TASK-3 In Progress, TASK-4 To Do depending on it and TASK-5 To Do with no dependencies, the picker returned TASK-4. CLAUDE.md promises "the lowest-ID task whose dependencies are all Done". The unit tests did not catch this because they mock a `Dependencies:` line the CLI never prints (`plugins/ralph/skills/ralph-run/tests/test_tasks.py`, `tests/python/test_task_picker_assignees.py`).

backlog.md 2.0.0 also breaks the other two regexes. It joins the metadata into one line, `Status: ○ To Do | Ordinal: 2000 | Assignee: @alice`, so `^Assignee:` never matches and the picker runs tasks another holder claimed. The parsed status also becomes `To Do | Ordinal: 2000 | Assignee: @alice`, which the `"To Do" in status` checks pass only by luck.

## Fix

Read JSON, which both versions print with the same fields. `backlog task <id> --json` prints `{"schemaVersion": 1, "kind": "task-view", "task": {...}}` (schemaVersion 2 on 2.0.0), where `task.status` is `"To Do"`, `task.assignees` is `["@alice"]` and `task.dependencies` is `["TASK-1"]`. `backlog task list -s "To Do" --json` prints `{"schemaVersion": N, "kind": "task-list", "tasks": [{"id": "TASK-2", "status": "To Do", ...}]}`. A missing task exits 1 with an empty stdout and the message on stderr. Use the same reader in `plugins/ralph/skills/ralph-run/scripts/ralph/preflight.py`, whose `--tasks` check parses `Status:` from `--plain` the same way. Read only the fields above and accept any `schemaVersion`. Check which backlog.md release introduced `--json`, and have preflight refuse an older CLI with a clear error.

## Out of scope

The rest of the 2.0.0 work (TASK-351). The devcontainer pin (TASK-349).
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 ralph/tasks.py reads tasks through 'backlog task <id> --json' and 'backlog task list -s <status> --json' and takes status, assignees and dependencies from the JSON; rg -n 'Status:|Dependencies:|Assignee:' on plugins/ralph/skills/ralph-run/scripts/ralph/tasks.py finds no parsing regex
- [x] #2 preflight.py's --tasks and To Do checks read the same JSON, and the 'is not To Do (status: ...)' error shows the bare status
- [x] #3 Real-CLI test (skipped when backlog is not on PATH): with TASK-1 In Progress, TASK-2 To Do depending on TASK-1 and TASK-3 To Do, pick_next_task() returns TASK-3; after TASK-1 is set Done it returns TASK-2
- [x] #4 Real-CLI test: a To Do task assigned to @alice is skipped for holder bob and picked for holder alice, and a bare @claude assignee does not block it
- [x] #5 The mocked unit tests in plugins/ralph/skills/ralph-run/tests/test_tasks.py and tests/python/test_task_picker_assignees.py mock JSON in the CLI's shape (schemaVersion 1 and 2) instead of the plain layout
- [x] #6 When 'backlog task list --json' exits non-zero or prints something other than JSON, preflight prints an ERROR naming the installed 'backlog --version' and the --json requirement and exits 1 (mock-backlog test)
- [x] #7 The real-CLI tests pass with backlog.md 1.57.4, and a run with backlog.md 2.0.0 first on PATH is recorded in the task notes (on the host if the devcontainer has only 1.57.4)
- [x] #8 uv run ruff check . and uv run pytest pass
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Commit: `de6518a` - task-350: read task status, assignees and dependencies from backlog --json

Plan: replace the --plain regex parsing in ralph/tasks.py with a --json reader (backlog_json, task_from_json, list_tasks) that reads only id/status/assignees/dependencies and accepts any schemaVersion; preflight reuses it (fetch_task for --tasks, list_tasks for the To Do check) and adds Check 0 refusing a CLI whose 'task list --json' fails, naming backlog --version and the minimum release. Mocked tests switch to JSON (schema 1 and 2); new tests/python/test_task_picker_real_backlog.py runs the real CLI.

--json introduction: bisected the backlog.md-linux-arm64 binaries (init, create a task with --dep and -a, then 'task 2 --json' + 'task list -s "To Do" --json' and check status/assignees/dependencies/ids). 1.48.0 rejects --json ('error: unknown option --json'); 1.49.0 is the first release that passes, so MIN_BACKLOG_VERSION = 1.49.0. Preflight against a real 1.48.0 project prints: ERROR: 'backlog task list --json' failed or printed no task-list JSON. Ralph reads tasks through --json, which needs backlog.md 1.49.0 or newer (backlog --version: 1.48.0); exit 1.

AC #7: real-CLI tests (tests/python/test_task_picker_real_backlog.py, test_task_picker_assignees.py) pass with 1.57.4 (devcontainer default, 3 passed) and with 2.0.0 first on PATH inside the devcontainer (npm install --prefix /tmp/bl200 backlog.md@2.0.0; PATH=/tmp/bl200/node_modules/.bin:$PATH uv run pytest -q tests/python/test_task_picker_real_backlog.py tests/python/test_task_picker_assignees.py -> 36 passed), and with 1.49.0 (3 passed). Full suite: 1694 passed, 4 skipped.

Review: APPROVED de6518abe846750ff5d41591e4b67b5014090f73

Done: tasks.py and preflight.py read backlog --json (min backlog.md 1.49.0); ruff clean, full pytest 1694 passed / 4 skipped.

Commit: `f241a2c` - task-350: bump plugin version to 0.26.1 (patch)
<!-- SECTION:NOTES:END -->
