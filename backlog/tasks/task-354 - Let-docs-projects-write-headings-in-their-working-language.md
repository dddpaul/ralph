---
id: TASK-354
title: Let docs projects write headings in their working language
status: Done
assignee: []
created_date: '2026-12-29T08:02:45Z'
updated_date: '2026-12-29T08:38:17Z'
labels: []
dependencies: []
priority: medium
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
## Why

ralph-init's docs conventions tell agents that document headings must be English "(naming-guard)". The guard does not check headings: `plugins/ralph/hooks/naming-guard.sh` looks only at the titles of `backlog task|doc|decision|draft create` and `backlog task edit --title`, and at `git checkout -b` branch names. R-DOCS-2 takes the "Terminology discipline" section of CLAUDE.md as its source, so in a docs project with a non-English working language, agents and the task-reviewer treat correct headings as defects. A documentation project reported this. The user decided that headings are written in the project's working language.

## What to change

1. `plugins/ralph/skills/ralph-init/templates/root/CLAUDE.conventions.docs.md`, section "Terminology discipline". Old sentence:

```text
Headings are in English (naming-guard); everything else is prose in the working language.
```

New sentence:

```text
Headings are written in the working language too; only backlog artifact titles (their filenames are derived from them) and branch names must be ASCII (naming-guard).
```

2. `plugins/ralph/skills/ralph-init/rules/task-reviewer-rules.docs.md`, R-DOCS-9: replace the bullet "Headings stay English where a naming hook enforces it (see R-DOCS-2)." with one saying that the report's headings are in the working language too. No hook checks them. R-DOCS-2 is correct and stays as it is.

3. ralph-init Upgrade Mode. The sentence sits below `## Project-Specific`, which upgrade never touches, so existing docs projects would keep it. Add a check/patch script in `plugins/ralph/skills/ralph-init/scripts/`, following the existing `check` / `patch` scripts there (for example `unpinned-backlog.sh`), and wire it into U2 (status), U3 (summary) and U4 (offer). It matches only the exact old sentence, shows the replacement, and patches only after the user confirms. State it in SKILL.md as a named exception to "the project block must never be touched". A project that reworded the sentence is left alone and not reported.

## Out of scope

- The service headings that brainstorm-rules.md sets for brainstorm documents: they are a handoff format and stay English.
- `naming-guard.sh` itself.
- Any other content below `## Project-Specific`.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 The old sentence "Headings are in English (naming-guard)" is gone from templates/root/CLAUDE.conventions.docs.md, and the new sentence from the description is there
- [x] #2 R-DOCS-9 in rules/task-reviewer-rules.docs.md no longer says that headings stay English and says the report headings use the working language; R-DOCS-2 is unchanged
- [x] #3 The new script's check reports a CLAUDE.md that contains the exact old sentence and passes one that has the new sentence, a reworded sentence, or no such section
- [x] #4 The new script's patch replaces only that sentence, leaves every other byte of CLAUDE.md unchanged, and changes nothing on a second run; tests cover this
- [x] #5 ralph-init SKILL.md U2, U3 and U4 describe the check and the confirm-first offer, and name it as the only exception to leaving the project block untouched
- [x] #6 The new script satisfies R-INFRA-3 (bash 3.2, BSD and GNU tools)
- [x] #7 uv run ruff check . and uv run pytest pass, and the template-parity and task-reviewer-rules-loading bats tests pass
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Plan: replace the sentence in the docs conventions template and the R-DOCS-9 bullet; add scripts/english-headings-sentence.sh (check/patch, prints only, awk with fixed-string match, keeps a missing final newline); wire it into SKILL.md U2/U3/U4/U5 as the one named exception to the untouched project block; tests in tests/python/test_upgrade_english_headings.py.

Commit: `0fcb6e9` - task-354: write docs headings in the working language and offer the fix on upgrade

Verified: ruff clean; pytest 1818 passed, 4 skipped; template-parity and task-reviewer-rules-loading bats pass. The script parses in the bash 3.2 test and uses only grep -aFnq, tail -c and POSIX awk (also tested under mawk when installed).

Review: APPROVED b4f68248f74ae1f8ded5132e0bd69a2578515668

Correction: the bash 3.2 parse test skips here (/bin/bash is version 5); only its static bash 4+ scan ran, and the reviewer read the script for 3.2 and BSD portability. Reviewer minor, not changed: the new script is mode 100644, like legacy-docs-rules.sh and managed-file-drift.sh; every caller runs it through bash. Done: the docs conventions and R-DOCS-9 put headings in the working language; upgrade offers existing projects the same sentence through english-headings-sentence.sh.

Commit: `fbfe6bf` - task-354: bump plugin version to 0.28.0 (minor)
<!-- SECTION:NOTES:END -->
