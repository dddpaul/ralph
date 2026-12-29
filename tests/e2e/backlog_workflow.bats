#!/usr/bin/env bats
# E2E tests for backlog workflow with mocked opencode

load '../helpers/common'

setup() {
  setup_test_dir
  TEST_REPO="$TEST_DIR/test-repo"
}

teardown() {
  cleanup_test_dir
}

create_test_repo() {
  mkdir -p "$TEST_REPO"
  cd "$TEST_REPO"
  git init
  git config user.email "test@test.com"
  git config user.name "Test User"
  
  # Create minimal backlog structure
  mkdir -p backlog/tasks backlog/docs
  echo "name: Test Project" > backlog/config.yml
  
  # Create test tasks
  cat > backlog/tasks/task-1-test-task-one.md <<'EOF'
---
id: TASK-1
title: Test task one
status: To Do
created_date: '2026-03-07'
---
# Test task one

Simple test task.
EOF

  cat > backlog/tasks/task-2-test-task-two.md <<'EOF'
---
id: TASK-2
title: Test task two
status: To Do
created_date: '2026-03-07'
---
# Test task two

Another test task.
EOF

  cat > backlog/tasks/task-3-test-task-three.md <<'EOF'
---
id: TASK-3
title: Test task three
status: To Do
created_date: '2026-03-07'
---
# Test task three

Third test task.
EOF
}

mock_opencode_completes_tasks() {
  mkdir -p "$TEST_DIR/bin"
  cat > "$TEST_DIR/bin/opencode" <<'SCRIPT'
#!/bin/bash
# Mock opencode that "completes" a task

# Find the first To Do task
TASK_FILE=$(find backlog/tasks -name "*.md" -exec grep -l "status: To Do" {} \; | head -1)

if [[ -n "$TASK_FILE" ]]; then
  # Update status to Done
  perl -i -pe 's/status: To Do/status: Done/' "$TASK_FILE"

  # Add some notes
  echo "" >> "$TASK_FILE"
  echo "## Notes" >> "$TASK_FILE"
  echo "Task completed by mock opencode" >> "$TASK_FILE"
fi

# Output completion signal
echo "## Task Summary"
echo "- Task: Mocked task completion"
echo "- What was implemented: Nothing (mock)"
echo "- Files changed: none"
echo "- Key decisions: none"
SCRIPT
  chmod +x "$TEST_DIR/bin/opencode"
  export PATH="$TEST_DIR/bin:$PATH"
}

mock_opencode_completes_all() {
  mkdir -p "$TEST_DIR/bin"
  cat > "$TEST_DIR/bin/opencode" <<'SCRIPT'
#!/bin/bash
# Mock opencode that marks all tasks as Done and signals completion

for TASK_FILE in backlog/tasks/*.md; do
  if [[ -f "$TASK_FILE" ]]; then
    perl -i -pe 's/status: To Do/status: Done/' "$TASK_FILE"
    perl -i -pe 's/status: In Progress/status: Done/' "$TASK_FILE"
  fi
done

echo "<promise>COMPLETE</promise>"
SCRIPT
  chmod +x "$TEST_DIR/bin/opencode"
  export PATH="$TEST_DIR/bin:$PATH"
}

# Mock backlog that answers `task list -s <status> --json` and
# `task <n> --json` in the CLI's JSON shape, read from the test repo's task files
# (mock_opencode_completes_all edits those files).
mock_backlog_list() {
  mkdir -p "$TEST_DIR/bin"
  cat > "$TEST_DIR/bin/backlog" <<EOF
#!/bin/bash
dir="$TEST_REPO/backlog/tasks"
EOF
  cat >> "$TEST_DIR/bin/backlog" <<'SCRIPT'
field() {
  sed -n "s/^$1: *//p" "$2" | head -1
}
task_json() {
  echo "{\"id\":\"$(field id "$1")\",\"title\":\"$(field title "$1")\",\"status\":\"$(field status "$1")\",\"assignees\":[],\"dependencies\":[]}"
}
if [[ "$1 $2 $3" == "task list -s" && "$5" == "--json" ]]; then
  tasks=""
  for f in "$dir"/*.md; do
    [[ "$(field status "$f")" == "$4" ]] || continue
    tasks="$tasks${tasks:+,}$(task_json "$f")"
  done
  echo "{\"schemaVersion\":1,\"kind\":\"task-list\",\"tasks\":[$tasks]}"
elif [[ "$1" == "task" && "$3" == "--json" ]]; then
  for f in "$dir"/*.md; do
    [[ "$(field id "$f")" == "TASK-${2#TASK-}" ]] || continue
    echo "{\"schemaVersion\":1,\"kind\":\"task-view\",\"task\":$(task_json "$f")}"
    exit 0
  done
  exit 1
fi
SCRIPT
  chmod +x "$TEST_DIR/bin/backlog"
  export PATH="$TEST_DIR/bin:$PATH"
}

@test "E2E: Initialize git repo and backlog in temp directory" {
  create_test_repo
  
  [[ -d "$TEST_REPO/.git" ]]
  [[ -d "$TEST_REPO/backlog/tasks" ]]
  [[ -f "$TEST_REPO/backlog/config.yml" ]]
}

@test "E2E: Create 3 simple tasks in To Do status" {
  create_test_repo
  
  TODO_COUNT=$(find backlog/tasks -name "*.md" -exec grep -l "status: To Do" {} \; | wc -l)
  [[ "$TODO_COUNT" -eq 3 ]]
}

@test "E2E: Run ralph.sh with mock opencode that completes tasks" {
  create_test_repo
  mock_backlog_list
  mock_opencode_completes_all
  
  cd "$TEST_REPO"
  
  # Run ralph with mock
  RALPH_SCRIPT="$PROJECT_ROOT/ralph.sh"
  run timeout 30 bash "$RALPH_SCRIPT" --tool opencode --timeout 0.05 5
  
  [[ "$output" == *"all tasks done"* ]]
}

@test "E2E: Verify tasks marked as Done after run" {
  create_test_repo
  mock_backlog_list
  mock_opencode_completes_all
  
  cd "$TEST_REPO"
  
  RALPH_SCRIPT="$PROJECT_ROOT/ralph.sh"
  run timeout 30 bash "$RALPH_SCRIPT" --tool opencode --timeout 0.05 5
  
  # Check all tasks are Done
  TODO_COUNT=$(find backlog/tasks -name "*.md" -exec grep -l "status: To Do" {} \; 2>/dev/null | wc -l || echo "0")
  [[ "$TODO_COUNT" -eq 0 ]]
}

@test "E2E: Cleanup temp files and directories after test" {
  create_test_repo
  
  [[ -d "$TEST_REPO" ]]
  
  # Teardown will clean up TEST_DIR which includes TEST_REPO
  cleanup_test_dir
  
  [[ ! -d "$TEST_REPO" ]]
}

@test "E2E: Full workflow with mock opencode" {
  create_test_repo
  mock_backlog_list
  mock_opencode_completes_all
  
  cd "$TEST_REPO"
  
  # Verify initial state
  TODO_COUNT=$(find backlog/tasks -name "*.md" -exec grep -l "status: To Do" {} \; | wc -l)
  [[ "$TODO_COUNT" -eq 3 ]]
  
  # Run ralph
  RALPH_SCRIPT="$PROJECT_ROOT/ralph.sh"
  run timeout 30 bash "$RALPH_SCRIPT" --tool opencode --timeout 0.05 5
  
  # Verify completion
  [[ "$status" -eq 0 ]]
  [[ "$output" == *"Ralph"* ]]
  TODO_COUNT=$(find backlog/tasks -name "*.md" -exec grep -l "status: To Do" {} \; | wc -l)
  [[ "$TODO_COUNT" -eq 0 ]]
}
