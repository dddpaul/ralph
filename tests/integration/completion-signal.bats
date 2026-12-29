#!/usr/bin/env bats
# Integration tests for completion signal detection

load '../helpers/common'

setup() {
  setup_test_dir
}

teardown() {
  cleanup_test_dir
}

mock_opencode_with_completion() {
  mkdir -p "$TEST_DIR/bin"
  cat > "$TEST_DIR/bin/opencode" <<'EOF'
#!/bin/bash
echo "Some output from opencode"
echo "<promise>COMPLETE</promise>"
EOF
  chmod +x "$TEST_DIR/bin/opencode"
  export PATH="$TEST_DIR/bin:$PATH"
}

mock_opencode_without_completion() {
  mkdir -p "$TEST_DIR/bin"
  cat > "$TEST_DIR/bin/opencode" <<'EOF'
#!/bin/bash
echo "Task completed successfully"
echo "Moving to next task"
EOF
  chmod +x "$TEST_DIR/bin/opencode"
  export PATH="$TEST_DIR/bin:$PATH"
}

@test "Script exits with code 0 on complete signal" {
  mock_backlog "TASK-1 - Test task"
  mock_opencode_with_completion
  
  cd "$PROJECT_ROOT"
  run timeout 10 bash ralph.sh --tool opencode 5
  
  [ "$status" -eq 0 ]
}

@test "Ralph run summary printed on completion" {
  mock_backlog "TASK-1 - Test task"
  mock_opencode_with_completion

  cd "$PROJECT_ROOT"
  run timeout 10 bash ralph.sh --tool opencode 5

  [[ "$output" == *"Ralph Run Summary"* ]]
  [[ "$output" == *"Exit reason:        all tasks done"* ]]
}

@test "Iteration count shown in completion summary" {
  mock_backlog "TASK-1 - Test task"
  mock_opencode_with_completion

  cd "$PROJECT_ROOT"
  run timeout 10 bash ralph.sh --tool opencode 5

  [[ "$output" == *"Iterations used:    1 of 5"* ]]
}

@test "No completion signal when not present" {
  mock_backlog "TASK-1 - Test task
TASK-2 - Another task"
  mock_opencode_without_completion

  cd "$PROJECT_ROOT"
  run timeout 10 bash ralph.sh --tool opencode 1

  [ "$status" -eq 0 ]
  [[ "$output" == *"max iterations reached"* ]]
}

@test "Detects completion signal preceded by other output" {
  mock_backlog "TASK-1 - Test task"
  mock_opencode_with_completion
  
  cd "$PROJECT_ROOT"
  run timeout 10 bash ralph.sh --tool opencode 3
  
  [ "$status" -eq 0 ]
  [[ "$output" == *"Ralph Run Summary"* ]]
}

@test "Ignores a completion signal quoted in a sentence" {
  mock_backlog "TASK-1 - Test task"
  mock_tool opencode "<promise>COMPLETE</promise> is not warranted: TASK-1 remains in To Do."

  cd "$PROJECT_ROOT"
  run timeout 10 bash ralph.sh --tool opencode 1

  [ "$status" -eq 0 ]
  [[ "$output" == *"max iterations reached"* ]]
}

@test "Goes on after a completion signal while an eligible task remains" {
  mock_backlog "TASK-1 - Test task
TASK-2 - Another task"
  mock_opencode_with_completion

  cd "$PROJECT_ROOT"
  run timeout 10 bash ralph.sh --tool opencode 5

  [ "$status" -eq 0 ]
  [[ "$output" == *"signalled completion, but TASK-2 is still eligible"* ]]
  [[ "$output" == *"Iterations used:    2 of 5"* ]]
  [[ "$output" == *"Exit reason:        all tasks done"* ]]
}
