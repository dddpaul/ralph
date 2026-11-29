#!/usr/bin/env bash
# Find (check) or fix (patch) a devcontainer base image on an older Node major
# than the shipped Dockerfile.base, in an assembled .devcontainer/Dockerfile.
#
#   outdated-node-base.sh check <Dockerfile>
#       Prints one line per finding. Exit 0 = clean, 1 = outdated base found.
#   outdated-node-base.sh patch <Dockerfile>
#       Prints the patched Dockerfile on stdout; never writes the file.
#       Exit 0 = patched text printed, 1 = nothing to patch, 3 = patch by hand.
#   Exit 2 = usage error or unreadable input.
#
# The base is the last FROM, the stage the devcontainer runs. It is outdated
# when its image is node:<major>... (optionally docker.io/ or library/
# prefixed) with a major below the one of the shipped base's FROM node: line,
# read at run time — the pre-TASK-347 base was node:20, older than the Node the
# pinned Claude Code requires. An untagged, named (lts, latest) or digest
# reference is not flagged.
#
# patch replaces the image on that FROM line with the shipped one; flags such
# as --platform and an "AS <name>" suffix are kept, as is every other line. It
# refuses (exit 3) a tag that is not a plain version with, at most, the shipped
# base's Debian suite as suffix (node:20-bullseye, node:20-slim, node:20-alpine):
# moving it would change the suite or the variant under the project's own
# packages and copies.
set -euo pipefail

usage() {
  echo "usage: outdated-node-base.sh check|patch <Dockerfile>" >&2
  exit 2
}
[ $# -eq 2 ] || usage
mode=$1
file=$2
case $mode in check | patch) ;; *) usage ;; esac
[ -r "$file" ] || { echo "outdated-node-base: cannot read $file" >&2; exit 2; }
here=$(cd "$(dirname "$0")" && pwd)
base=$here/../templates/devcontainer/Dockerfile.base
shipped=$(awk 'toupper($1) == "FROM" && $2 ~ /^node:/ { ref = $2 } END { print ref }' "$base" 2>/dev/null) || shipped=
[ -n "$shipped" ] || { echo "outdated-node-base: no FROM node: line in $base" >&2; exit 2; }

# shellcheck disable=SC2016  # $-fields belong to awk, not the shell
prog='
function by_hand(why) { print "outdated-node-base: " why "; patch by hand" > "/dev/stderr"; exit 3 }
# The Node major of a node:<tag> reference, or -1 when it names none.
function major(ref,   tag) {
  sub(/^(docker\.io\/)?(library\/)?/, "", ref)
  if (ref !~ /^node:[0-9]/) return -1
  tag = substr(ref, 6)
  sub(/[^0-9].*$/, "", tag)
  return tag + 0
}
BEGIN {
  want = major(shipped)
  suite = shipped; sub(/^node:[0-9.]+/, "", suite)
}
{ L[NR] = $0 }
toupper($1) == "FROM" {
  ref = ""
  for (i = 2; i <= NF; i++) if ($i !~ /^--/) { ref = $i; break }
  sub(/\r$/, "", ref)
  basel = NR; baseref = ref
}
END {
  have = major(baseref)
  found = basel && have >= 0 && have < want
  if (mode == "check") {
    if (found) printf "line %d: %s — Node %d is older than the shipped base %s\n", basel, baseref, have, shipped
    exit found
  }
  if (!found) { print "outdated-node-base: nothing to patch" > "/dev/stderr"; exit 1 }
  tag = baseref; sub(/^.*node:/, "", tag)
  rest = tag; sub(/^[0-9]+(\.[0-9]+)*/, "", rest)
  if (rest != "" && rest != suite)
    by_hand("line " basel ": " baseref " is not a plain node:<version>" suite " tag")
  # Splice the shipped reference in place of the old one, keeping the spacing.
  at = 4 + index(substr(L[basel], 5), baseref)
  line = substr(L[basel], 1, at - 1) shipped substr(L[basel], at + length(baseref))
  for (i = 1; i <= NR; i++) print (i == basel ? line : L[i])
}
'
exec awk -v mode="$mode" -v shipped="$shipped" "$prog" "$file"
