---
id: TASK-357
title: >-
  Install drawio and PlantUML in the docs devcontainer and raise its shared
  memory
status: In Progress
assignee: []
created_date: '2026-12-29T13:12:12Z'
updated_date: '2026-12-29T13:43:32Z'
labels: []
dependencies: []
priority: medium
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
## Why

Documentation projects draw schemes in `.drawio` files, and Ralph has to export them to PNG inside the devcontainer to check the picture. The docs image has LibreOffice, poppler, pandoc and pptxgenjs, but no drawio and no PlantUML. Requested by the anketa project, which carries its own copies of such blocks.

## What to change

1. `plugins/ralph/skills/ralph-init/templates/devcontainer/lang/Dockerfile.install.docs`: append a drawio block. Use the current release, 33.0.9 (owner's decision), pinned by version and checksum. The block below is adapted from one that works with 29.7.9; 33.0.9 is a newer major, so the package list, the wrapper and the flags are unproven until the host check has run:

```dockerfile
# ---- draw.io (headless PNG export of .drawio files) ----
# Electron needs the listed runtime libraries, and xvfb-run needs xauth.
# devcontainer.json sets --shm-size=1g: on Docker's default 64 MB /dev/shm the
# export fails with "Empty export data".
RUN set -eu; \
    ARCH="$(dpkg --print-architecture)"; \
    case "$ARCH" in \
      amd64) SHA=906389db3214e431909eff8b882f06cbd28df363fecc77def066b6ce0f4ca8de ;; \
      arm64) SHA=c0643be40f757f560ad0445c8be56629edbf3103d1d281a9d6505a55cb77eb64 ;; \
      *) echo "drawio: unsupported architecture $ARCH" >&2; exit 1 ;; \
    esac; \
    wget -q -O /tmp/drawio.deb "https://github.com/jgraph/drawio-desktop/releases/download/v33.0.9/drawio-${ARCH}-33.0.9.deb"; \
    echo "$SHA  /tmp/drawio.deb" | sha256sum -c -; \
    apt-get update; \
    apt-get install -y --no-install-recommends /tmp/drawio.deb xvfb xauth \
      libgbm1 libnss3 libasound2 libxss1 libxtst6 libgtk-3-0 libnotify4; \
    rm /tmp/drawio.deb; \
    rm -rf /var/lib/apt/lists/*

# Electron needs --no-sandbox without extra privileges; xvfb-run gives it a display.
RUN printf '#!/bin/sh\nexec xvfb-run -a drawio --no-sandbox "$@"\n' > /usr/local/bin/drawio-headless \
    && chmod +x /usr/local/bin/drawio-headless
```

   The checksums are the asset digests GitHub publishes for that release.

2. `--shm-size=1g` goes into `runArgs` of the shared `plugins/ralph/skills/ralph-init/templates/devcontainer/devcontainer.json`, for every project type (owner's decision: it is only an upper limit), with a short comment on why. Mirror it in this repo's `.devcontainer/devcontainer.json`, which is identical to the template today. Keep `runArgs` on one line: `plugins/ralph/skills/ralph-init/scripts/merge-runargs.sh` reads only a single-line array. A project that added the flag itself must end up with it once.

3. `plugins/ralph/skills/ralph-init/SKILL.md`: describe drawio and `drawio-headless` where Init covers the docs devcontainer. The "Project `runArgs` in `devcontainer.json`" paragraph uses `--shm-size=1g` as its example of a project's own element; pick another example, since the template now ships it. `tests/python/test_managed_file_drift.py` uses the flag the same way (`SHM`), so its cases need another element to keep testing what they claim.

4. `plugins/ralph/skills/ralph-init/templates/root/CLAUDE.conventions.docs.md`: one line with the export command, next to the LibreOffice one.

5. PlantUML, in the same `Dockerfile.install.docs`. Documentation projects draw sequence diagrams in `.puml` files (the arch-puml skill) and render them in the container. Use the current release, 1.2026.10 (owner's decision: Debian bookworm's package is 1.2020.2), pinned by version and checksum, with a `plantuml` command on PATH that passes its arguments through:

```dockerfile
# ---- PlantUML ----
# graphviz lays out non-sequence diagrams; fonts-dejavu-core has the Cyrillic
# glyphs, without which such labels render as empty boxes.
RUN set -eu; \
    apt-get update; \
    apt-get install -y --no-install-recommends default-jre-headless graphviz fonts-dejavu-core; \
    rm -rf /var/lib/apt/lists/*; \
    mkdir -p /opt/plantuml; \
    wget -q -O /opt/plantuml/plantuml.jar "https://github.com/plantuml/plantuml/releases/download/v1.2026.10/plantuml-1.2026.10.jar"; \
    echo "e9bc9e6b2eb715e8c0c929f3dcb5fc1923be13f37599b09c293c66d354e88686  /opt/plantuml/plantuml.jar" | sha256sum -c -; \
    printf '#!/bin/sh\nexec java -Djava.awt.headless=true -jar /opt/plantuml/plantuml.jar "$@"\n' > /usr/local/bin/plantuml; \
    chmod +x /usr/local/bin/plantuml
```

   The block is unproven until the host check has run. Do not install Debian's `plantuml` package next to it. Mention PlantUML in SKILL.md and give the command `plantuml -charset UTF-8 -failfast2 -tpng file.puml` in `CLAUDE.conventions.docs.md`, next to the drawio one.

## Scope cuts

- No upgrade step for existing Dockerfiles (owner's decision). `ralph-init upgrade` never regenerates `.devcontainer/Dockerfile`, so existing docs projects add or replace the blocks by hand; say so in SKILL.md. The `runArgs` change does reach them, through the existing merge.
- Other language fragments stay as they are.

## Notes for the implementer

The Ralph devcontainer cannot run docker, so the owner's host session runs the two "Host check" criteria after the merge. In an autonomous run, leave them unchecked, record them in the notes as host follow-ups, and do not treat them as blockers. Merging changes `.devcontainer/devcontainer.json`, so the next Ralph run in this repo needs `rebuild=true`.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Dockerfile.install.docs installs drawio-desktop 33.0.9 for amd64 and arm64, checks the package's SHA-256, and fails the build on another architecture
- [x] #2 Dockerfile.install.docs creates an executable /usr/local/bin/drawio-headless that runs drawio through xvfb-run with --no-sandbox
- [x] #3 The template devcontainer.json and this repo's .devcontainer/devcontainer.json both have --shm-size=1g in a one-line runArgs array and are identical
- [x] #4 A test merges a project file that already has --shm-size=1g with the new template and finds the flag exactly once
- [ ] #5 Host check: in an image assembled from Dockerfile.base and the docs fragments, run with --shm-size=1g, drawio-headless -x -f png -o out.png sample.drawio writes a non-empty PNG (result recorded in the notes)
- [x] #6 ralph-init SKILL.md names drawio-headless, says existing docs projects add the block by hand, and no longer gives --shm-size=1g as an example of a project's own runArgs element
- [x] #7 CLAUDE.conventions.docs.md gives the drawio-headless PNG export command
- [x] #8 uv run ruff check ., uv run pytest and bats tests/unit tests/integration tests/e2e pass
- [x] #9 Dockerfile.install.docs installs PlantUML 1.2026.10 from the release jar, checks its SHA-256, installs default-jre-headless, graphviz and fonts-dejavu-core, and creates an executable /usr/local/bin/plantuml that passes its arguments to the jar
- [ ] #10 Host check: in the same image, plantuml -charset UTF-8 -failfast2 -tpng sample.puml with a Cyrillic label writes a non-empty PNG in which the label is readable (result recorded in the notes)
- [x] #11 ralph-init SKILL.md names PlantUML in the docs image, and CLAUDE.conventions.docs.md gives the plantuml PNG command
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Plan: append the drawio and PlantUML blocks from this task to Dockerfile.install.docs; add --shm-size=1g to runArgs in the template and live devcontainer.json; update SKILL.md, CLAUDE.conventions.docs.md and README; move test_managed_file_drift.py to another project-own element and add a merge-once test; test the RUN steps with stub tools, since docker is unavailable here.

Commit: `efe2045` - task-357: install drawio and PlantUML in the docs devcontainer and raise /dev/shm

Verification on the branch: ruff clean; pytest 1844 passed, 4 skipped; bats 288/288. All three pinned downloads were fetched from the release URLs and their SHA-256 match the pins. The PlantUML jar is Java 11 bytecode (bookworm's default JRE is 17) and contains the -failfast2 option.
HOST FOLLOW-UP (AC #5, AC #10, left unchecked: no docker in the Ralph devcontainer): after the merge, build the image from Dockerfile.base and the docs fragments, run it with --shm-size=1g, and record the results of 'drawio-headless -x -f png -o out.png sample.drawio' and 'plantuml -charset UTF-8 -failfast2 -tpng sample.puml' with a Cyrillic label.
The next Ralph run in this repo needs rebuild=true, because .devcontainer/devcontainer.json changed.
<!-- SECTION:NOTES:END -->
