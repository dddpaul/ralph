---
id: TASK-357
title: >-
  Install drawio and PlantUML in the docs devcontainer and raise its shared
  memory
status: Done
assignee: []
created_date: '2026-12-29T13:12:12Z'
updated_date: '2026-12-29T14:55:02Z'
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
- [x] #5 Host check: in an image assembled from Dockerfile.base and the docs fragments, run with --shm-size=1g, drawio-headless -x -f png -o out.png sample.drawio writes a non-empty PNG (result recorded in the notes)
- [x] #6 ralph-init SKILL.md names drawio-headless, says existing docs projects add the block by hand, and no longer gives --shm-size=1g as an example of a project's own runArgs element
- [x] #7 CLAUDE.conventions.docs.md gives the drawio-headless PNG export command
- [x] #8 uv run ruff check ., uv run pytest and bats tests/unit tests/integration tests/e2e pass
- [x] #9 Dockerfile.install.docs installs PlantUML 1.2026.10 from the release jar, checks its SHA-256, installs default-jre-headless, graphviz and fonts-dejavu-core, and creates an executable /usr/local/bin/plantuml that passes its arguments to the jar
- [x] #10 Host check: in the same image, plantuml -charset UTF-8 -failfast2 -tpng sample.puml with a Cyrillic label writes a non-empty PNG in which the label is readable (result recorded in the notes)
- [x] #11 ralph-init SKILL.md names PlantUML in the docs image, and CLAUDE.conventions.docs.md gives the plantuml PNG command
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Plan: append the drawio and PlantUML blocks from this task to Dockerfile.install.docs; add --shm-size=1g to runArgs in the template and live devcontainer.json; update SKILL.md, CLAUDE.conventions.docs.md and README; move test_managed_file_drift.py to another project-own element and add a merge-once test; test the RUN steps with stub tools, since docker is unavailable here.

Commit: `efe2045` - task-357: install drawio and PlantUML in the docs devcontainer and raise /dev/shm

Verification on the branch: ruff clean; pytest 1844 passed, 4 skipped; bats 288/288. All three pinned downloads were fetched from the release URLs and their SHA-256 match the pins. The PlantUML jar is Java 11 bytecode (bookworm's default JRE is 17) and contains the -failfast2 option.
HOST FOLLOW-UP (AC #5, AC #10, left unchecked: no docker in the Ralph devcontainer): after the merge, build the image from Dockerfile.base and the docs fragments, run it with --shm-size=1g, and record the results of 'drawio-headless -x -f png -o out.png sample.drawio' and 'plantuml -charset UTF-8 -failfast2 -tpng sample.puml' with a Cyrillic label.
The next Ralph run in this repo needs rebuild=true, because .devcontainer/devcontainer.json changed.

Commit: `69277af` - task-357: say the drawio export can fail on a 64 MB /dev/shm

Review: CHANGES REQUESTED aaf661e9e22a1e0d199b343bbf28aee960528642. One blocking finding, R-CORE-6: the diff changes external-tool versions and a docker run argument, so the results of AC #5 and AC #10 must be in these notes BEFORE the merge. This supersedes the "after the merge" timing in the task body and in the note above, because R-CORE-3 does not let a task body relax a rule. No code defect was found. The minor finding (the export "can fail", not "fails", on 64 MB /dev/shm) is fixed in 69277af7cef76716bbf304ed55245275eafb9660.
Partial evidence from the reviewer, in the arm64 Ralph container without docker or root: apt resolved both package lists on bookworm; draw.io 33.0.9 under a manually started Xvfb exported a one-shape diagram (rc 0, 4106-byte PNG) and PlantUML 1.2026.10 on Java 17 rendered sample.puml (rc 0, 2093-byte PNG); Cyrillic is readable in both. Not covered: the image build, --shm-size=1g, the drawio-headless wrapper with xvfb-run, graphviz diagrams, amd64.
BLOCKED on the host check; the task stays In Progress and unmerged. On the host, on branch task-357 in the repo root, run this with bash, look at both PNGs in the printed directory and record the output here, check AC #5 and #10, then have task-reviewer review again and finish steps 5 and 6 of the lifecycle (version bump included):
```bash
D=plugins/ralph/skills/ralph-init/templates/devcontainer; W=$(mktemp -d "$HOME/ralph-docs-357.XXXXXX")
cp $D/init-firewall.sh "$W/"
awk -v d="$D/lang" '
  function put(f, l) { while ((getline l < f) > 0) print l; close(f) }
  /^\{\{LANGUAGE_STAGE\}\}$/ { put(d "/Dockerfile.lang.docs"); next }
  /^\{\{LANGUAGE_INSTALL\}\}$/ { put(d "/Dockerfile.install.docs"); next }
  { print }' $D/Dockerfile.base > "$W/Dockerfile"
v() { sed -n "s/.*\"$1\": \"\([0-9.]*\)\".*/\1/p" $D/devcontainer.json; }
printf '%s\n' '<mxfile><diagram name="p"><mxGraphModel><root><mxCell id="0"/><mxCell id="1" parent="0"/><mxCell id="2" value="Проверка" vertex="1" parent="1"><mxGeometry x="20" y="20" width="160" height="60" as="geometry"/></mxCell></root></mxGraphModel></diagram></mxfile>' > "$W/sample.drawio"
printf '%s\n' '@startuml' 'Клиент -> Банк : Запрос' '@enduml' > "$W/sample.puml"
docker build -t ralph-docs-357 --build-arg TZ=UTC --build-arg CLAUDE_CODE_VERSION="$(v CLAUDE_CODE_VERSION)" --build-arg BACKLOG_MD_VERSION="$(v BACKLOG_MD_VERSION)" --build-arg UV_VERSION="$(v UV_VERSION)" "$W"
docker run --name ralph-docs-357 --shm-size=1g -v "$W:/in:ro" ralph-docs-357 sh -c 'df -h /dev/shm; mkdir /tmp/o && cp /in/sample.* /tmp/o && cd /tmp/o && drawio-headless -x -f png -o out.png sample.drawio; echo "drawio rc=$?"; plantuml -charset UTF-8 -failfast2 -tpng sample.puml; echo "plantuml rc=$?"; ls -l'
docker cp ralph-docs-357:/tmp/o "$W/result"; docker rm ralph-docs-357; echo "$W/result"
```

Host check (2026-12-29, macOS arm64 host, docker in colima; AC #5 and #10): image assembled from Dockerfile.base and the docs fragments with the template's pinned build args; docker build rc 0. An earlier attempt stopped at 'uv python install' in Dockerfile.base on a download timeout, a network failure outside this diff. The image was built from aaf661e; 69277af changes only comments in the fragment. Run as node with --shm-size=1g (/dev/shm 1.0G): 'drawio-headless -x -f png -o out.png sample.drawio' rc 0, 5880-byte 424x64 PNG; PlantUML version 1.2026.10; 'plantuml -charset UTF-8 -failfast2 -tpng sample.puml comp.puml' rc 0, 3183-byte sequence diagram and 1885-byte component diagram (graphviz). All three PNGs viewed: Cyrillic labels and edge labels are readable. drawio prints harmless dbus errors on stderr. The same small samples also export with a 64 MB /dev/shm, so the flag's effect on large diagrams was not measured here. amd64 was not built.

Review: APPROVED 129bb6aee49be87bfdaf414b38ae8280806d678b

Final gate on the macOS host at the reviewed commit: ruff clean, pytest and bats (288) pass. The next Ralph run in this repo needs rebuild=true.

Commit: `e274824` - task-357: bump plugin version to 0.29.1 (patch)
<!-- SECTION:NOTES:END -->
