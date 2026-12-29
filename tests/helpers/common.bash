#!/usr/bin/env bash
# Common test helpers for ralph.sh tests

# Get the project root directory
PROJECT_ROOT="$(cd "$(dirname "$BATS_TEST_FILENAME")/../.." && pwd)"

# NOTE: There is intentionally no shared RALPH_SCRIPT here. The bash
# orchestrator was removed in task-156 (cutover to the Python orchestrator);
# its behavior is now covered by the pytest suite under
# plugins/ralph/skills/ralph-run/tests/. Integration tests that still exercise
# the launch path invoke `bash ralph.sh` (the thin shim) relative to
# $PROJECT_ROOT after `cd "$PROJECT_ROOT"`.

# Print a fresh, canonicalized temp directory. Rooted at BATS_TEST_TMPDIR when
# set (per-test, cleaned up by bats, and writable even where the system temp
# dir is not, e.g. a sandboxed agent session); plain mktemp -d otherwise, so
# the helper works outside a bats run. Canonicalize (pwd -P) so the path
# matches the shim's canonicalized RALPH_PROJECT_ROOT (also pwd -P): on macOS
# the temp dir lives under /var/folders, a symlink to /private/var/...; without
# this shim.bats's resolved-path comparisons (override / plugin-cache tiers)
# false-fail. No-op on Linux.
make_temp_dir() {
  local dir
  if [[ -n "${BATS_TEST_TMPDIR:-}" ]]; then
    dir="$(mktemp -d "$BATS_TEST_TMPDIR/tmp.XXXXXX")" || return 1
  else
    dir="$(mktemp -d)" || return 1
  fi
  (cd "$dir" && pwd -P)
}

# Create a temporary test directory
setup_test_dir() {
  TEST_DIR="$(make_temp_dir)"
  export TEST_DIR
  export RALPH_STATUS_FILE="$TEST_DIR/.ralph-status.json"
  export RALPH_RUN_LOG="$TEST_DIR/.ralph-run.log"
  export RALPH_HEARTBEAT_FILE="$TEST_DIR/.ralph-heartbeat"
  # Tests that invoke `bash ralph.sh` (relative) hit the thin shim, which resolves
  # ralph_orchestrator.py via $RALPH_ORCHESTRATOR (tier 1) or the install recorded
  # in the plugin registry (tier 2). Point the tier-1 override at the in-tree
  # orchestrator so the shim runs it instead of whatever plugin-cache copy is
  # installed (shim.bats unsets this to exercise the other tiers in isolation).
  export RALPH_ORCHESTRATOR="$PROJECT_ROOT/plugins/ralph/skills/ralph-run/scripts/ralph_orchestrator.py"
}

# Cleanup temporary test directory
cleanup_test_dir() {
  if [[ -n "${TEST_DIR:-}" ]]; then
    rm -rf "$TEST_DIR"
  fi
}

# Mock the backlog CLI with To Do tasks only
# Usage: mock_backlog "TASK-1 - First
# TASK-2 - Second"
# A task the mocked tool leaves in To Do is not picked again (TASK-324), so a
# test that needs N iterations lists N tasks.
mock_backlog() {
  mock_backlog_multi "$1"
}

# Mock the devcontainer CLI
mock_devcontainer() {
  mkdir -p "$TEST_DIR/bin"
  cat > "$TEST_DIR/bin/devcontainer" <<EOF
#!/bin/bash
echo "Devcontainer mocked"
EOF
  chmod +x "$TEST_DIR/bin/devcontainer"
  export PATH="$TEST_DIR/bin:$PATH"
}

# Mock AI tools (claude, opencode)
mock_tool() {
  local tool="$1"
  local output="${2:-AI tool mocked}"
  mkdir -p "$TEST_DIR/bin"
  cat > "$TEST_DIR/bin/$tool" <<EOF
#!/bin/bash
echo "$output"
EOF
  chmod +x "$TEST_DIR/bin/$tool"
  export PATH="$TEST_DIR/bin:$PATH"
}

# Create a fake backlog structure for testing
create_fake_backlog() {
  mkdir -p "$TEST_DIR/backlog/tasks"
  echo "# Task 1" > "$TEST_DIR/backlog/tasks/task-1.md"
}

# Mock opencode to capture arguments to a log file
# opencode receives prompt as argument (opencode run "$PROMPT"), not stdin
mock_opencode_with_log() {
  local log_file="$1"
  mkdir -p "$TEST_DIR/bin"
  cat > "$TEST_DIR/bin/opencode" <<EOF
#!/bin/bash
echo "\$*" > "$log_file"
echo "Mocked"
EOF
  chmod +x "$TEST_DIR/bin/opencode"
  export PATH="$TEST_DIR/bin:$PATH"
}

# Mock backlog with per-status "TASK-N - title" lines
# Usage: mock_backlog_multi "todo tasks" "done tasks" "in progress tasks"
# Answers `task list -s <status> --json` and `task <n> --json` in the CLI's JSON
# shape; a task listed under several statuses is viewed with the first one, in
# the order To Do, In Progress, Done. The lists live in $TEST_DIR/backlog-mock/,
# where a mocked tool can rewrite them to move a task.
mock_backlog_multi() {
  mkdir -p "$TEST_DIR/bin" "$TEST_DIR/backlog-mock"
  printf '%s\n' "$1" > "$TEST_DIR/backlog-mock/To Do"
  printf '%s\n' "${2:-No tasks found}" > "$TEST_DIR/backlog-mock/Done"
  printf '%s\n' "${3:-No tasks found}" > "$TEST_DIR/backlog-mock/In Progress"
  cat > "$TEST_DIR/bin/backlog" <<EOF
#!/bin/bash
dir="$TEST_DIR/backlog-mock"
EOF
  cat >> "$TEST_DIR/bin/backlog" <<'EOF'
tasks_json() {
  sed -n 's/^ *\(TASK-[0-9][0-9]*\) .*/{"id":"\1","status":"'"$1"'","assignees":[],"dependencies":[]}/p' "$dir/$1"
}
if [[ "$1 $2 $3" == "task list -s" ]]; then
  echo "{\"schemaVersion\":1,\"kind\":\"task-list\",\"tasks\":[$(tasks_json "$4" | paste -sd, -)]}"
elif [[ "$1" == "task" ]]; then
  for status in "To Do" "In Progress" "Done"; do
    task="$(tasks_json "$status" | grep "\"TASK-$2\"")" || continue
    echo "{\"schemaVersion\":1,\"kind\":\"task-view\",\"task\":$task}"
    exit 0
  done
  exit 1
fi
EOF
  chmod +x "$TEST_DIR/bin/backlog"
  export PATH="$TEST_DIR/bin:$PATH"
}
