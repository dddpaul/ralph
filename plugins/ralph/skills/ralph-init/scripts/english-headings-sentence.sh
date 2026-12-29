#!/usr/bin/env bash
# Find (check) or replace (patch) the sentence of the docs conventions that told
# projects to write document headings in English.
#
#   english-headings-sentence.sh check <CLAUDE.md>
#       Prints one line per finding. Exit 0 = clean, 1 = old sentence found.
#   english-headings-sentence.sh patch <CLAUDE.md>
#       Prints the patched file on stdout; never writes the file.
#       Exit 0 = patched text printed, 1 = nothing to patch.
#   Exit 2 = usage error or unreadable input.
#
# The sentence sits below "## Project-Specific", which upgrade otherwise never
# touches. naming-guard checks backlog titles and branch names, not headings.
# Only the exact shipped sentence matches: a project that reworded it (or
# wrapped it over two lines) has made it its own and is not reported. Every
# other byte is kept, CRLF line endings and a missing final newline included.
set -euo pipefail

OLD='Headings are in English (naming-guard); everything else is prose in the working language.'
NEW='Headings are written in the working language too; only backlog artifact titles (their filenames are derived from them) and branch names must be ASCII (naming-guard).'

usage() {
  echo "usage: english-headings-sentence.sh check|patch <CLAUDE.md>" >&2
  exit 2
}
[ $# -eq 2 ] || usage
mode=$1
file=$2
case $mode in check | patch) ;; *) usage ;; esac
[ -f "$file" ] && [ -r "$file" ] || { echo "english-headings-sentence: cannot read $file" >&2; exit 2; }

# Byte semantics: a stray non-UTF-8 byte must not stop or alter the copy.
export LC_ALL=C

if ! grep -aFq -- "$OLD" "$file"; then
  [ "$mode" = check ] && exit 0
  echo "english-headings-sentence: nothing to patch" >&2
  exit 1
fi
if [ "$mode" = check ]; then
  grep -aFn -- "$OLD" "$file" | while IFS=: read -r line _; do
    echo "line $line: says that headings are in English; naming-guard does not check headings"
  done
  exit 1
fi

# awk ends every record with a newline, so the last one is printed only when
# the file has it. $(...) strips a newline: empty means the file ends with one.
final_newline=0
[ -n "$(tail -c 1 "$file")" ] || final_newline=1
exec awk -v old="$OLD" -v new="$NEW" -v final_newline="$final_newline" '
{
  rest = $0; out = ""
  while ((at = index(rest, old)) > 0) {
    out = out substr(rest, 1, at - 1) new
    rest = substr(rest, at + length(old))
  }
  if (NR > 1) printf "\n"
  printf "%s", out rest
}
END { if (final_newline) printf "\n" }
' "$file"
