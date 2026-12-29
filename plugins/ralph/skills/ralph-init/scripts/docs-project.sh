#!/usr/bin/env bash
# Recognise a Documentation / Mixed project and keep its .obsidian/ local.
#
#   docs-project.sh detect <project-dir>
#       Exit 0 = Documentation / Mixed: .obsidian/ exists, or the last
#       docs_rules line in .claude/task-reviewer.conf is docs_rules=on.
#       Exit 1 = neither.
#   docs-project.sh check <project-dir>
#       Prints one line per pending change. Exit 0 = nothing pending (or not a
#       Documentation / Mixed project), 1 = something is.
#   docs-project.sh apply <project-dir>
#       Makes the pending changes to .gitignore and .claude/task-reviewer.conf
#       and prints one line per change. Only appends; a second run changes
#       nothing. Never untracks a file: that needs the user's answer.
#   Exit 2 = usage error or unreadable project directory.
#
# Obsidian rewrites .obsidian/app.json whenever a setting changes, so the whole
# folder is ignored. A fresh clone then lacks it, and docs_rules=on is what
# still marks the project (and applies the shared docs rules in task-reviewer).
set -euo pipefail

usage() {
  echo "usage: docs-project.sh detect|check|apply <project-dir>" >&2
  exit 2
}
[ $# -eq 2 ] || usage
mode=$1
project=${2%/}
case $mode in detect | check | apply) ;; *) usage ;; esac
[ -n "$project" ] && [ -d "$project" ] && [ -r "$project" ] ||
  { echo "docs-project: cannot read $2" >&2; exit 2; }

IGNORE=$project/.gitignore
CONF=$project/.claude/task-reviewer.conf
KEEP_CONF='!.claude/task-reviewer.conf'
for file in "$IGNORE" "$CONF"; do
  [ ! -e "$file" ] || { [ -f "$file" ] && [ -r "$file" ]; } ||
    { echo "docs-project: cannot read $file" >&2; exit 2; }
done

# The task-reviewer agent reads the setting with the same pattern.
has_docs_rules() {
  [ -f "$CONF" ] && grep -q '^[[:space:]]*docs_rules[[:space:]]*=' "$CONF"
}
docs_rules_on() {
  has_docs_rules || return 1
  [ "$(sed -n 's/^[[:space:]]*docs_rules[[:space:]]*=[[:space:]]*//p' "$CONF" |
    tail -n 1 | sed 's/[[:space:]]*$//')" = on ]
}
is_docs() { [ -d "$project/.obsidian" ] || docs_rules_on; }

# A line that ignores the whole folder: .obsidian, .obsidian/, .obsidian/*,
# .obsidian/**, each also anchored with / or prefixed with **/.
ignores_folder() {
  [ -f "$IGNORE" ] &&
    grep -Eq '^(/|\*\*/)?\.obsidian(/|/\*|/\*\*)?[[:space:]]*$' "$IGNORE"
}
# An older .gitignore lacks the re-include line, so the setting would stay local.
conf_ignored() {
  git -C "$project" check-ignore -q .claude/task-reviewer.conf 2>/dev/null
}
has_keep_conf() { [ -f "$IGNORE" ] && grep -Fxq -- "$KEEP_CONF" "$IGNORE"; }
# append <file> <line>...: end an unterminated last line first.
append() {
  local target=$1
  shift
  if [ -s "$target" ] && [ -n "$(tail -c 1 "$target")" ]; then echo >> "$target"; fi
  printf '%s\n' "$@" >> "$target"
}

if [ "$mode" = detect ]; then
  is_docs && exit 0
  exit 1
fi
is_docs || exit 0

pending=0
if ! ignores_folder; then
  pending=1
  if [ "$mode" = apply ]; then
    append "$IGNORE" \
      '# Obsidian (local settings: Obsidian rewrites them whenever one changes)' \
      '.obsidian/'
    echo ".gitignore: .obsidian/ appended"
  else
    echo ".gitignore: no line ignores the whole .obsidian/ folder"
  fi
fi
if ! has_docs_rules; then
  pending=1
  if [ "$mode" = apply ]; then
    mkdir -p "$project/.claude"
    append "$CONF" 'docs_rules=on'
    echo ".claude/task-reviewer.conf: docs_rules=on added"
  else
    echo ".claude/task-reviewer.conf: no docs_rules line"
  fi
fi
if conf_ignored; then
  pending=1
  if [ "$mode" = apply ]; then
    if ! has_keep_conf; then
      append "$IGNORE" "$KEEP_CONF"
      echo ".gitignore: $KEEP_CONF appended"
    fi
    # The line has no effect above .claude/* or under an ignored .claude/.
    if conf_ignored; then
      echo "docs-project: WARN: .claude/task-reviewer.conf is still ignored by git; a fresh clone will not have docs_rules" >&2
    fi
  else
    echo ".gitignore: .claude/task-reviewer.conf is ignored, so a fresh clone lacks docs_rules"
  fi
fi
[ "$mode" = apply ] && exit 0

if [ -n "$(git -C "$project" ls-files -- .obsidian 2>/dev/null)" ]; then
  pending=1
  echo ".obsidian/: tracked by git"
fi
exit "$pending"
