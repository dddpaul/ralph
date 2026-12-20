#!/usr/bin/env bash
# Find (check) or fix (patch) an npm step that installs backlog.md with no
# version in the final stage of an assembled .devcontainer/Dockerfile.
#
#   unpinned-backlog.sh check <Dockerfile>
#       Prints one line per finding. Exit 0 = clean, 1 = unpinned backlog found.
#   unpinned-backlog.sh patch <Dockerfile>
#       Prints the patched Dockerfile on stdout; never writes the file.
#       Exit 0 = patched text printed, 1 = nothing to patch, 3 = patch by hand.
#   Exit 2 = usage error or unreadable input.
#
# Docker caches the npm layer, so a bare backlog.md is resolved once and then
# moves to whatever npm has the next time the step re-runs (a Claude Code bump,
# an edit to the RUN line, --no-cache) — the pre-TASK-349 layout. A RUN in the
# final stage is flagged when it runs npm install and names backlog.md with no
# version or with a tag that is neither a concrete X.Y.Z nor BACKLOG_MD_VERSION.
# Instructions are read with backslash continuations joined and comment lines
# dropped.
#
# patch rewrites a bare backlog.md the way Dockerfile.base installs it:
# backlog.md@${BACKLOG_MD_VERSION}, a guard that refuses a value that is not
# X.Y.Z ahead of the npm line, and `backlog --version` checked against the pin
# at the end of the RUN. ARG BACKLOG_MD_VERSION and
# LABEL dev.ralph.backlog-md-version go after ARG CLAUDE_CODE_VERSION and
# LABEL dev.ralph.claude-code-version when those two directly precede the RUN,
# else directly above the RUN, so no RUN sits between the ARG and the install.
# It refuses (exit 3) a tagged backlog.md, more than one flagged RUN or
# backlog.md token, an ARG BACKLOG_MD_VERSION already in the final stage, and
# an npm line that neither starts the RUN nor continues it with "&&".
set -euo pipefail

usage() {
  echo "usage: unpinned-backlog.sh check|patch <Dockerfile>" >&2
  exit 2
}
[ $# -eq 2 ] || usage
mode=$1
file=$2
case $mode in check | patch) ;; *) usage ;; esac
[ -r "$file" ] || { echo "unpinned-backlog: cannot read $file" >&2; exit 2; }

# shellcheck disable=SC2016  # $-fields and ${...} belong to awk and Docker
prog='
function trim(s) { sub(/^[ \t]+/, "", s); sub(/[ \t\r]+$/, "", s); return s }
function keyword(i,   w) { w = trim(IT[i]); sub(/[ \t].*$/, "", w); return toupper(w) }
function by_hand(why) { print "unpinned-backlog: " why "; patch by hand" > "/dev/stderr"; exit 3 }
function bare(s) { sub(/\r$/, "", s); return s }
# The backlog.md tokens of instruction text t: count in NT, the last in TOK.
function tokens(t,   k, w, m) {
  m = split(t, w, /[ \t]+/); NT = 0; TOK = ""
  for (k = 1; k <= m; k++) if (w[k] ~ /^backlog\.md(@|$)/) { NT++; TOK = w[k] }
  return NT
}
function pinned(tok,   tag) {
  if (tok == "backlog.md") return 0
  tag = substr(tok, 12)
  return tag ~ /^[0-9]+\.[0-9]+\.[0-9]+$/ || tag ~ /^\$\{?BACKLOG_MD_VERSION\}?$/
}
BEGIN {
  ARG_LINE = "ARG BACKLOG_MD_VERSION"
  LABEL_LINE = "LABEL dev.ralph.backlog-md-version=\"${BACKLOG_MD_VERSION}\""
  GUARD1 = "{ echo \"${BACKLOG_MD_VERSION}\" | grep -Eqx '"'"'[0-9]+\\.[0-9]+\\.[0-9]+'"'"' \\"
  GUARD2 = "    || { echo \"BACKLOG_MD_VERSION must be a concrete X.Y.Z, got '"'"'${BACKLOG_MD_VERSION}'"'"'\" >&2; exit 1; }; } \\"
  CHECK = "  && backlog --version | grep -qxF \"${BACKLOG_MD_VERSION}\""
}
{
  L[NR] = $0
  line = $0; sub(/\r$/, "", line)
  if (line ~ /^[ \t]*(#|$)/) next
  if (!cont) { n++; IS[n] = NR; IT[n] = "" }
  cont = (line ~ /\\[ \t]*$/)
  if (cont) sub(/\\[ \t]*$/, "", line)
  IT[n] = IT[n] " " line; IE[n] = NR
}
END {
  fs = 0
  for (i = 1; i <= n; i++) if (keyword(i) == "FROM") fs = i
  nf = 0; nb = 0; ar = 0
  for (i = fs + 1; i <= n; i++) {
    t = trim(IT[i])
    if (keyword(i) == "ARG" && t ~ /^[^ \t]+[ \t]+BACKLOG_MD_VERSION([ \t=]|$)/) ar = i
    if (keyword(i) != "RUN" || t !~ /npm[ \t]+(install|i|add)([ \t]|$)/ || !tokens(t)) continue
    if (NT > 1 || !pinned(TOK)) { nf++; F[nf] = i; FT[nf] = TOK; nb += NT }
  }
  if (mode == "check") {
    for (k = 1; k <= nf; k++)
      printf "line %d: npm installs %s with no pinned version; the next rebuild of that step takes whatever npm has\n", IS[F[k]], FT[k]
    exit (nf > 0)
  }
  if (nf == 0) { print "unpinned-backlog: nothing to patch" > "/dev/stderr"; exit 1 }
  if (nf > 1 || nb > 1) by_hand("backlog.md is installed more than once in the final stage")
  r = F[1]
  if (FT[1] != "backlog.md") by_hand("line " IS[r] ": " FT[1] " is a tag, not a version")
  if (ar) by_hand("line " IS[ar] ": ARG BACKLOG_MD_VERSION is already declared")
  # The physical line that names backlog.md.
  bl = 0
  for (k = IS[r]; k <= IE[r]; k++) if (bare(L[k]) ~ /(^|[ \t])backlog\.md([ \t\\]|$)/) { bl = k; break }
  if (!bl) by_hand("line " IS[r] ": backlog.md spans a line break")
  cr = (L[IE[r]] ~ /\r$/) ? "\r" : ""
  if (bl == IS[r]) {
    if (bare(L[bl]) !~ /^[ \t]*[Rr][Uu][Nn][ \t]+[^ \t]/) by_hand("line " bl ": the RUN line has no command")
    head = bare(L[bl]); sub(/^[ \t]*[Rr][Uu][Nn][ \t]+/, "", head)
    pre = "RUN " GUARD1 cr "\n" GUARD2 cr "\n"; npm = "  && " head
  } else {
    if (bare(L[bl]) !~ /^[ \t]*&&/) by_hand("line " bl ": the npm line does not continue the RUN with &&")
    pre = "  && " GUARD1 cr "\n" GUARD2 cr "\n"; npm = bare(L[bl])
  }
  if (bare(L[IE[r]]) ~ /&&[ \t]*\\?[ \t]*$/) by_hand("line " IE[r] ": the RUN ends with &&")
  npm = pin(npm)
  # Where the ARG and the LABEL go: after the Claude pair, else above the RUN.
  p = r - 1
  if (p > fs + 1 && keyword(p) == "LABEL" && index(IT[p], "dev.ralph.claude-code-version") \
      && keyword(p - 1) == "ARG" && trim(IT[p - 1]) ~ /^[^ \t]+[ \t]+CLAUDE_CODE_VERSION$/ \
      && IS[p] == IE[p] && IS[p - 1] == IE[p - 1]) { aat = IE[p - 1]; lat = IE[p] }
  else { aat = IS[r] - 1; lat = aat }
  if (aat == 0) by_hand("no line above the npm RUN")
  for (i = 1; i <= NR; i++) {
    out = (i == bl) ? pre npm cr : L[i]
    if (i == IE[r]) out = bare(out) " \\" cr "\n" CHECK cr
    print out
    if (i == aat) print ARG_LINE cr
    if (i == lat) print LABEL_LINE cr
  }
}
# Pin the first bare backlog.md token of s.
function pin(s,   k, c) {
  for (k = 1; k <= length(s); k++) {
    if (substr(s, k, 10) != "backlog.md") continue
    c = substr(s, k + 10, 1)
    if ((k == 1 || substr(s, k - 1, 1) ~ /[ \t]/) && (c == "" || c ~ /[ \t\\]/))
      return substr(s, 1, k + 9) "@${BACKLOG_MD_VERSION}" substr(s, k + 10)
  }
  return s
}
'
exec awk -v mode="$mode" "$prog" "$file"
