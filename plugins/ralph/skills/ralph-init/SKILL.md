---
name: ralph-init
description: "Bootstrap Ralph autonomous agent infrastructure in a new project. Sets up ralph.sh, CLAUDE.md, git hooks, backlog, .devcontainer, .gitignore, and skills. Triggers on: ralph init, bootstrap ralph, setup ralph, init ralph, initialize ralph, upgrade ralph, ralph upgrade, update ralph files."
---

# Ralph Project Bootstrapper

Set up Ralph autonomous agent infrastructure in an existing git repository.

All template files are in the `templates/` directory next to this SKILL.md. Read each template, customize as needed, and write to the target project.

**Important:** Do NOT start implementing features or creating tasks. Just set up the infrastructure.

---

## Prerequisites

Ralph's orchestrator is Python. It runs via `uv` with PEP 723 inline metadata that pins Python 3.14 + `pydantic>=2.5`.

- **DevContainer projects** (Step 2 Q3 answer A): `uv` and Python 3.14 are baked into the container by Step 3.6 — no host install needed.
- **Host-mode projects** (Step 2 Q3 answer B): install `uv` on the host using your OS package manager. Common forms:

  - macOS: `brew install uv`
  - Arch Linux: `pacman -S uv`
  - Fedora: `dnf install uv`
  - Cross-platform (already have Python + pipx): `pipx install uv`

  Last-resort fallback, only if no package manager ships `uv` for your distro: `curl -LsSf https://astral.sh/uv/install.sh | sh` (review the script first).

  Python 3.14 is fetched lazily on first `uv run`, or you can pre-install with `uv python install 3.14`.

---

## Step 1: Preflight Checks

```bash
git rev-parse --git-dir    # Must be a git repo
command -v backlog          # Must have backlog CLI
```

If `backlog` is missing: `npm install -g backlog.md`
If not a git repo: `git init -b master`

```bash
bash -c '. "$1" && ralph_resolve_plugin . skills/ralph-run/scripts/ralph_orchestrator.py' _ \
  "${CLAUDE_PLUGIN_ROOT}/skills/ralph-init/templates/shims/resolve-plugin.sh" >/dev/null || {
  echo "ERROR: the ralph plugin cannot be resolved through Claude Code's plugin registry (reason above)."
  echo "Install it (and jq) first, then re-run ralph-init:"
  echo "  /plugin marketplace add dddpaul/ralph"
  echo "  /plugin install ralph@dddpaul-ralph"
  exit 1
}
```

The check runs the registry resolver (`templates/shims/resolve-plugin.sh`) that the git hook shims, `ralph.sh` and `refine.sh` all embed: it reads `<config>/plugins/installed_plugins.json` with `jq` (`<config>` is `$CLAUDE_CONFIG_DIR`, else `$HOME/.claude`) and takes the first `ralph@dddpaul-ralph` entry that applies to this clone, so a leftover cache folder or a fork called `ralph` does not count. It prints one reason on stderr when it fails — no registry, no applicable entry, a missing install, or no `jq` — and `jq` is a hard requirement here, because the shims need it too.

The project-root `ralph.sh` written in Step 3.1 is a thin shim that resolves the Ralph orchestrator wherever the plugin is installed — by precedence (`$RALPH_ORCHESTRATOR` explicit override, then the install Claude Code recorded in `<config>/plugins/installed_plugins.json`, else error) — and `exec`s it via `uv run`. Absent an override, the orchestrator comes from that registered install, found with `jq`; if the ralph plugin is not installed the shim has nothing to exec, the git hook shims Step 3.11 installs block every commit, and the bootstrap is broken. Hard-stop here and instruct the user to install the plugin first.

The same plugin also ships the `task-reviewer` agent (`agents/task-reviewer.md`, resolved as `ralph:task-reviewer`), so this check covers it too — no user-level copy under `~/.claude/agents/` is needed.

---

## Step 2: Clarifying Questions

Ask with lettered options for quick answers (e.g. "0A, 1A, 2C, 3B, 4A"):

```
0. What type of project?
   A. Code — software project with build/lint/test pipeline
   B. Documentation — Obsidian vault, architecture docs, presentations
   C. Mixed — code + documentation

1. What is your primary language/runtime?
   A. TypeScript / Node.js
   B. Python
   C. Go
   D. Other: [please specify]

2. What are your quality check commands?
   A. npm run build && npm run lint && npm test
   B. pytest && mypy . && ruff check .
   C. go build ./... && go vet ./... && go test ./...
   D. Other: [please specify]

3. Do you need the DevContainer (sandboxed execution with firewall)?
   A. Yes — I want isolated autonomous runs
   B. No — I'll run Ralph directly on my machine

4. Which AI tool will you use with Ralph?
   A. Claude Code
   B. opencode

5. Will several hosts share this project's backlog through one origin (shared-backlog protocol)?
   A. No (default)
   B. Yes — opt in. Also give this host's holder (e.g. @laptop) and, optionally,
      the checks command integrate runs before it pushes
```

**Project type behavior:**
- **Code (0A):** All questions apply as normal.
- **Documentation (0B):** Skip Q1 and Q2. Language defaults to `docs` (Python + Node.js runtime). Quality checks are N/A — leave Build/Lint/Test empty or mark as N/A in CLAUDE.md.
- **Mixed (0C):** All questions apply. In step 3.6, use the language from Q1 for Dockerfile assembly. Obsidian config (step 3.9) is also generated.

---

## Step 3: Generate Files

**Skip any file that already exists** unless the user says `--force`. For skipped files, print `[skip] <file> already exists`.

### 3.1 `ralph.sh` and `refine.sh`
Read `templates/root/ralph.sh` → write to project root. Make executable (`chmod +x`).

Read `templates/root/refine.sh` → write to project root. Make executable (`chmod +x`). Seed it unconditionally, alongside `ralph.sh`: both are thin shims that resolve their orchestrator (`ralph_orchestrator.py` / `refine_orchestrator.py`) from the plugin install recorded in Claude Code's plugin registry when no explicit override is set, so the same plugin-not-installed hard-stop below applies to `refine.sh`.

### 3.2 `CLAUDE.md`
Read `templates/root/CLAUDE.md` → replace ALL `<FILL IN ...>` placeholders in `## Project-Specific` with actual values from the user's answers. Parse quality commands (Q2) into separate build, lint, and test entries.

**Documentation projects (0B):** Set Language to `Markdown / Python`, and set Build, Lint, and Test to `N/A`. Use `docs` as the `<lang>` for conventions lookup.

**Language conventions:** If `templates/root/CLAUDE.conventions.<lang>.md` exists for the chosen language (e.g. `python`, `docs`), read it and append its contents after the `### Conventions` section. This adds language-specific rules (package management, code style, etc.).

Write to project root.

### 3.3 Unicode normalization (the git hooks come from the plugin)
Init copies **no git hook bodies**. The pre-commit, commit-msg and post-commit bodies ship in the plugin (`plugins/ralph/git-hooks/`), and Step 3.11's `migrate-plugin-hooks.sh clone` installs one fixed shim under each of the three names that runs the installed plugin's body. A plugin update then reaches the hooks with no per-project run. pre-commit rejects a commit when a staged path duplicates an existing tree path under a different Unicode normalization (NFD vs NFC) — see TASK-136 for the downstream incident that prompted it — and runs the 125-byte filename-length guard bundled beside it in the plugin, the cap that keeps names inside the ~140-byte ecryptfs/Syncthing budget, Windows MAX_PATH, and archive round-trips.

Bootstrap git's Unicode normalization here so working-tree paths are recorded in NFC even on macOS APFS, which hands filenames back in NFD:

```bash
git config --local core.precomposeunicode true
```

This setting plus the pre-commit guard form a belt-and-suspenders defense: the config catches new files written via macOS, the hook catches NFD bytes that slip in via patch import, `git mv`, or a foreign filesystem.

### 3.4 `.gitignore`
Append missing entries (don't duplicate existing lines):
```
# Ralph working files (generated during runs)
backlog/.ralph-status.json
backlog/.ralph-run.log
backlog/.ralph-launch.log
backlog/.ralph-heartbeat

# OS files
.DS_Store

# Claude Code (ignore local overrides, track project config)
.claude/*
!.claude/ralph.json
!.claude/settings.json
!.claude/task-reviewer-rules.md
!.claude/task-reviewer.conf
!.claude/brainstorm-rules.md
!.claude/hooks/

# Python virtualenv (also the devcontainer .venv volume mountpoint)
.venv/
```
Do NOT add `backlog/` — task files should be committed. `!.claude/ralph.json` keeps the plugin-hooks marker Step 3.11 writes trackable (the migration script adds the line too when it is missing). `!.claude/settings.json` and `!.claude/hooks/` are for the project's own hooks: Init writes neither.

### 3.5 Backlog
Skip if `backlog/` directory already exists. Otherwise run non-interactively using the repo directory name as the project name:
```bash
backlog init <project-name> --defaults --agent-instructions none
backlog config set remoteOperations false       # avoids SSH passphrase prompts on every CLI call
backlog config set checkActiveBranches false    # avoids backlog CLI stalls in offline / restricted-git envs
```
Use `--agent-instructions none` because CLAUDE.md is already generated by this skill.

### 3.6 `.devcontainer/` (only if user said Yes to Q3)
Assemble the Dockerfile from base + language snippets, then write four files:

**Dockerfile assembly:** Read `templates/devcontainer/Dockerfile.base`. Replace `{{LANGUAGE_STAGE}}` with contents of `templates/devcontainer/lang/Dockerfile.lang.<lang>` and `{{LANGUAGE_INSTALL}}` with contents of `templates/devcontainer/lang/Dockerfile.install.<lang>`, where `<lang>` is one of: `node`, `python`, `go`, `docs`. For "Other" languages, use `node` as the base and add a comment for the user to customize. For Documentation projects (0B), use `docs` as the language.

- Assembled Dockerfile → `.devcontainer/Dockerfile`. Then run `bash ${CLAUDE_PLUGIN_ROOT}/skills/ralph-init/scripts/stale-runtime-copy.sh check .devcontainer/Dockerfile`; it must exit 0 with no output. It flags any `COPY --from=<stage or image>` of `/usr/local`, `/usr/local/bin` or `/usr/local/lib` whose image does not pin the same Debian suite as the devcontainer base (the last `FROM`) — the rule `tests/python/test_devcontainer_python_runtime.py` pins on the fragments. The shipped fragments pass; a hand-written stage for an "Other" language may not, and Upgrade Mode runs the same check (see "Stale language-runtime copy on upgrade" in U4).
- `templates/devcontainer/devcontainer.json` → `.devcontainer/devcontainer.json` — update app label and port if specified
- `templates/devcontainer/init-firewall.sh` → `.devcontainer/init-firewall.sh`
- `templates/devcontainer/container-settings.local.json` → `.devcontainer/container-settings.local.json` — copy verbatim; it is the container's `.claude/settings.local.json` (see the "shared `.claude`" note below)

**Host-side prerequisites for devcontainer auth (macOS):** the template forwards `CLAUDE_CODE_OAUTH_TOKEN` from the host into the container with the name-only runArgs entry `--env=CLAUDE_CODE_OAUTH_TOKEN`: given a name without `=value`, docker copies the value from its own environment, which it inherits from the devcontainer CLI and so from the host shell. It is deliberately **not** a `containerEnv` entry: the devcontainer CLI turns a containerEnv value into `docker run -e NAME=value`, and that `docker run` process stays alive for the container's lifetime, so the token would be visible in the host's `ps` output to any process that can list processes. Keep it one element, not the pair `"-e", "CLAUDE_CODE_OAUTH_TOKEN"` — `merge-runargs.sh` drops every project runArgs element the template already has, so a template `"-e"` would strip a project's own `"-e"` and leave its value as a stray `docker run` argument. macOS hosts store Claude OAuth credentials in the system Keychain (not on disk), so the bind-mounted host credentials file is empty inside the container. Without the env-var forward, `claude` inside the container fails auth. After running `ralph-init`, tell the user to do the following on the host (one-time setup, token is valid for ~1 year):

1. **Mint a long-lived token** by running `claude setup-token` once on the host. Reference: https://code.claude.com/docs/en/authentication.md#generate-a-long-lived-token

2. **Export the token from the shell's always-sourced env file** so it propagates to non-interactive subshells. zsh users: add the export to `~/.zshenv` (NOT `~/.zshrc` — the latter is interactive-only). bash users: the equivalent always-sourced env file. macOS Keychain users can pull the token from Keychain inside that env file:

   ```sh
   export CLAUDE_CODE_OAUTH_TOKEN="$(security find-generic-password -a "$USER" -s "claude-code-oauth-token" -w 2>/dev/null)"
   ```

3. **GUI-app caveat:** VS Code launched from Dock/Spotlight does **not** source the shell's env file, so the `docker run` it starts has no `CLAUDE_CODE_OAUTH_TOKEN` to copy and the container gets none. Either (a) restart VS Code from a terminal that has the token in its environment, or (b) run `launchctl setenv CLAUDE_CODE_OAUTH_TOKEN <value>` once for a launchd-domain export visible to all GUI apps.

4. **`launchctl setenv` does not persist across reboots.** Either re-run it after each reboot, or persist via a launchd plist (e.g. `~/Library/LaunchAgents/com.user.claude-oauth.plist` with a `RunAtLoad` `launchctl setenv` invocation).

**Graceful degradation:** when the host shell does not export the token, `--env=CLAUDE_CODE_OAUTH_TOKEN` leaves the variable unset in the container and the container starts unaffected. The existing host Keychain auth path stays intact for non-devcontainer use.

**Do not** commit the token value anywhere — only the env var name, in `--env=CLAUDE_CODE_OAUTH_TOKEN`, belongs in `devcontainer.json`.

**No user-env probe on `devcontainer exec`:** the template sets `"userEnvProbe": "none"`. By default (`loginInteractiveShell`) every `devcontainer exec` first runs a login shell in the container and re-sends the environment it prints as `docker exec -e NAME=value` flags. That environment holds `CLAUDE_CODE_OAUTH_TOKEN` and `MCP_GATEWAY_TOKEN`, so both values would be visible in the host's `ps` output for each exec's lifetime — and every Ralph iteration is one such exec, lasting up to the iteration timeout. The name-only forwards above do not help here; only skipping the probe does. Nothing is lost: a `docker exec` process inherits the container's own env, so the tokens, `PATH`, `claude` and `uv` are all still there. What the probe added besides secrets is the locale from `~/.zshrc` and shell cosmetics, so the template puts `LANG` and `LC_ALL` in `remoteEnv` instead, set to `C.UTF-8` — the one UTF-8 locale the base image ships (`locale -a` lists only `C`, `C.utf8` and `POSIX`), whereas the `en_US.UTF-8` that `~/.zshrc` exports is not generated and makes bash, perl and Python warn or fail on `setlocale`. They are not secrets, so their `-e` flags are harmless. The setting lives in `devcontainer.json`, so it overrides the CLI's `--default-user-env-probe` and also covers a manual `devcontainer exec`.

**Shared `.claude`, with one file overridden (keeps host and container in sync):** `workspaceMount` bind-mounts the host project folder at `/workspace`, so the container sees the project's own `.claude/` directly — `.claude/skills/**`, `.claude/hooks/**`, and `CLAUDE.md` are the same bytes on both sides, host edits are visible to the container immediately, and a container-side commit can never carry a stale copy back into git. Exactly one file has to differ: `bwrap` cannot create mount namespaces on Docker Desktop macOS, so Claude Code's sandbox must be **off** inside the container while the host keeps it **on**. The template therefore binds a single container-specific file over that one path:

```
"source=${localWorkspaceFolder}/.devcontainer/container-settings.local.json,target=/workspace/.claude/settings.local.json,type=bind"
```

`.devcontainer/container-settings.local.json` carries only the sandbox switch:

```json
{
  "sandbox": {
    "enabled": false
  }
}
```

No permission allowlist belongs in it — Ralph launches `claude` with `--dangerously-skip-permissions` inside the container, so the allowlist is never consulted there. The override wins over the user-level `${localEnv:HOME}/.claude` bind above it, and the host's own project `.claude/settings.local.json` is untouched because nothing is mounted over the directory any more. On the host, the sandbox (`enabled`, `autoAllowBashIfSandboxed`) comes from the user settings, which hold the plugin's `user-settings.json` fragment (Step 3.7a).

Two lifecycle hooks go with it:

```
"initializeCommand": "sh -c 'mkdir -p .claude && { [ -s .claude/settings.local.json ] || echo {} > .claude/settings.local.json; }'",
"postCreateCommand": "sudo chown node:node /workspace/.venv && git config --global --add safe.directory /workspace",
```

- `initializeCommand` runs **on the host** before the container starts, with its working directory pinned to the workspace folder (so the relative path is correct and `${localWorkspaceFolder}` is unnecessary). Without it, a fresh clone with no `.claude/settings.local.json` lets Docker create the bind destination as a 0-byte file that the host's own Claude Code cannot parse. `[ -s ]` makes it idempotent and leaves a real file alone. `mkdir -p .claude` runs first because a fresh clone may have no `.claude` at all (gitignored or never committed): the redirect would then fail, `sh -c` would exit non-zero, and the devcontainer CLI aborts container creation.
- `safe.directory` is not optional. `/workspace` presents as root-owned inside the container (that is how Docker Desktop's file-sharing layer maps the workspace bind) while the container user is `node`, so git refuses the repository with `fatal: detected dubious ownership` and Ralph gets no `status` and no `commit`. The container user can already write to both the worktree and `.git`; only the permission is missing. Do **not** rely on a long-lived container where someone set this by hand — recreating the container loses it.

The single-file bind is deliberately **not** `readonly`: a container-side write to a tracked file is cosmetic and visible in review, whereas a read-only mount would break every run if any startup path wrote that file.

**Second bind of the user `~/.claude` at its own host path (makes plugin agents resolve):** the template binds the host `~/.claude` **twice** — once at `/home/node/.claude`, and once at the literal host path:

```
"source=${localEnv:HOME}/.claude,target=/home/node/.claude,type=bind",
"source=${localEnv:HOME}/.claude,target=${localEnv:HOME}/.claude,type=bind",
```

and points the config root at the second one:

```
"CLAUDE_CONFIG_DIR": "${localEnv:HOME}/.claude",
```

It looks like a duplicate and it is not. A skills directory is merely scanned, but a **plugin** is resolved through an absolute path recorded in a registry: `~/.claude/plugins/known_marketplaces.json` stores `installLocation` and `plugins/installed_plugins.json` stores `installPath`, both as **host** paths (e.g. `/Users/<user>/.claude/plugins/marketplaces/<name>`). With only the `/home/node/.claude` bind the same directory is present under a different name, which is exactly what the registry cannot follow, so every user plugin fails with `Marketplace <name> failed to load: cache-miss`. The consequence is silent and severe: the `task-reviewer` agent shipped by `ralph@dddpaul-ralph` never registers, so the Review step of the Task Lifecycle degrades to a plain agent reading a rules file — and still reports APPROVED. The second bind makes the recorded path resolve to the same bytes.

`CLAUDE_CONFIG_DIR` points at that same host path — `"CLAUDE_CONFIG_DIR": "${localEnv:HOME}/.claude"`, **not** `/home/node/.claude`. The two names are binds of one directory, so the choice changes nothing about *which bytes* are read; it changes the root Claude Code **writes** into the registries. Rooted at `/home/node` a container run records `installLocation` / `installPath` values that do not exist on the host, and the host then refuses each one — `Marketplace <name> has a corrupted installLocation (/home/node/...) — expected a path inside <config>/plugins/marketplaces` — for every marketplace in the file, not just ralph's; `/plugin marketplace update` cannot repair it either, because the directory it wants to pull is absent on that machine. Rooted at the host path both machines record and resolve the same shape. The `/home/node/.claude` bind stays as the `$HOME` alias so anything that ignores `CLAUDE_CONFIG_DIR` still lands on the shared directory. Never "fix" cache-miss by editing those two registry JSON files instead: `/home/node/.claude` is a read-write bind of the host's real `~/.claude`, so rewriting a path there breaks the host. Registering the marketplace through `extraKnownMarketplaces` in project settings does not work either — the stale `known_marketplaces.json` entry wins and cache-miss persists.

Verify it **inside the container** after a recreate:

```bash
claude plugin list                             # ralph@dddpaul-ralph -> enabled, not "cache-miss"
claude plugin details ralph@dddpaul-ralph      # Agents (2)  task-reviewer, ralph-reviewer
```

Both commands work without auth, so they are usable even where `claude -p` in the container is not logged in. On a host whose `$HOME` is literally `/home/node` the two binds collapse to the same target; the second one can be dropped there, since the first already puts the directory at the recorded path — but note that U4 rewrites this file from the template, so such a local edit does not survive an upgrade and has to be reapplied (or better, raised as a template change).

**User-global hooks run in the container too (guard host-only ones in `settings.json`):** because the container shares the user `~/.claude`, Claude Code there loads the user's global `settings.json` — including its `hooks`. Inside the container `$HOME` is `/home/node` and only `~/.claude` is mounted, so a hook whose executable lives anywhere else on the host (`$HOME/.config/...`, `/Users/<user>/...`) fails on every event with `/bin/sh: 1: <path>: not found`. The ralph-run preflight names each such hook with a `WARNING: user hook not reachable in the devcontainer` line when `devcontainer=true`; Ralph never edits user hooks. The contract is `DEVCONTAINER=true`, which `Dockerfile.base` sets in the image: guard the hook **command in `settings.json`**, not the script — the script is exactly what the container cannot reach, so a guard inside it never runs:

```bash
[ "${DEVCONTAINER:-}" = true ] || "$HOME/.config/claude-trim/claude-trim" --hook
```

On the host the guard is false and the hook runs as before; in the container it short-circuits silently. Do not "fix" the failure by making such tools reachable (mounting `~/.config` or copying the tool in). claude-trim is the worked example why: it treats a transcript as ownerless when `ps -p <pid>` cannot find the Claude pid recorded in `~/.claude/sessions/*.json`, and the container's pid namespace sees no host process — so a reachable claude-trim's SessionStart sweep would trim the transcripts of live host sessions. The "not found" failure is protective; the guard only makes it quiet.

**`.venv` volume overlay (keeps the container virtualenv off the host):** `workspaceMount` bind-mounts the host project folder at `/workspace`, so anything the container writes under it lands on the host. For a Python project that includes `.venv/` — `uv sync` inside the container rewrites `.venv/pyvenv.cfg` to a container-only interpreter home (`/home/node/.local/share/uv/python/cpython-<ver>-linux-<arch>-gnu/bin`) and repoints `.venv/bin/python` at it. Back on the host that symlink dangles, so `uv run ...` and the ralph-run preflight fail until the user does `rm -rf .venv && uv sync`. The template therefore mounts a named volume over that one path:

```
"source=claude-code-project-venv-${devcontainerId},target=/workspace/.venv,type=volume"
```

This is the **only** remaining volume overlay under `/workspace` — the `.claude` directory is a plain shared bind, per the "Shared `.claude`" note above. `postCreateCommand` chowns the volume because Docker creates a fresh named volume root-owned, so `sudo chown node:node /workspace/.venv` must run before `uv` writes there as `node`. The image's sudoers rule grants `node` exactly this chown (`/bin/chown node\:node /workspace/.venv`) besides `init-firewall.sh` — an unrestricted chown would let `node` take over the sudo-allowed firewall script — so changing the command means changing the rule in `Dockerfile.base` too. The container gets its own Linux virtualenv, the host keeps its own, and neither sees the other. Nothing needs to seed the volume: `uv` builds the environment on first use, and it repairs a stale one by itself after an image rebuild (`Ignoring existing virtual environment linked to non-existent Python interpreter` → `Removed virtual environment` → recreate). For non-Python projects the overlay is inert — an empty volume, plus an empty `.venv/` mountpoint directory in the project root, which is why Step 3.4 gitignores `.venv/` for every language.

To confirm both overlays are live, run this **inside the container** after a rebuild — each one shows up as its own mount nested inside the host bind mount:

```bash
awk '$5 == "/workspace" || $5 ~ /^\/workspace\// { print $5, $(NF-2) }' /proc/self/mountinfo
# /workspace                            virtiofs   <- host bind mount (Docker Desktop macOS)
# /workspace/.claude/settings.local.json virtiofs   <- container settings bind; absent means it did not apply
# /workspace/.venv                      ext4       <- .venv volume; absent means it did not apply
```

`/workspace/.claude` itself must **not** appear as its own filesystem — if it does, the container is still running the old whole-directory volume and needs a recreate. Two more checks for the shared bind: `md5sum .claude/ralph.json` must match on host and in the container, and `git status` must work as `node` with no manual config.

A `mounts` or lifecycle-hook change needs **Dev Containers: Rebuild Container** (or `--rebuild` / `/ralph-run rebuild=true`) — a restart will not pick it up, because `mounts`, `initializeCommand`, and `postCreateCommand` are all read only when the container is created.

**Node base (the CLI must run on a Node it supports):** `Dockerfile.base` builds the devcontainer stage `FROM node:24-bookworm`. The pinned Claude Code declares `engines.node >=22.0.0`, so a Node 20 base prints `npm warn EBADENGINE` at the npm step and runs the CLI on an unsupported runtime; Node 20 is also out of support since 2026-04-30, and Node 24 is supported until 2028-04-30. The tag names its Debian suite so the suite does not move when the image's default does: `stale-runtime-copy.sh` compares that suite with every copied runtime stage, and the apt packages the fragments install (the docs set: `libreoffice-impress-nogui`, `poppler-utils`, `build-essential`, `pandoc`, and the libraries, Java and fonts the diagram tools below need) are bookworm's. Upgrade Mode moves an older base to the same tag (see "Outdated Node base on upgrade" in U4).

**Diagram tools in the docs image:** `Dockerfile.install.docs` installs two renderers, each pinned by version and SHA-256, so Ralph can render a diagram to PNG inside the container and check the picture:

- **draw.io** (`drawio-desktop` 33.0.9, amd64 and arm64; the build fails on another architecture). Run it as `drawio-headless`, a wrapper that gives Electron a display through `xvfb-run` and passes `--no-sandbox`: `drawio-headless -x -f png -o out.png file.drawio`. It needs the `--shm-size=1g` that the template's `runArgs` carry for every project type: on Docker's default 64 MB `/dev/shm` the export can fail with "Empty export data".
- **PlantUML** (release jar 1.2026.10 on `default-jre-headless`, with `graphviz` for non-sequence diagrams and `fonts-dejavu-core` for Cyrillic labels). Run it as `plantuml`: `plantuml -charset UTF-8 -failfast2 -tpng file.puml`. Do not install Debian's `plantuml` package next to it: bookworm ships 1.2020.2.

Upgrade Mode never regenerates `.devcontainer/Dockerfile`, so an existing docs project adds the two blocks by hand: copy them from `templates/devcontainer/lang/Dockerfile.install.docs` into the final stage, before `USER node`, replacing any draw.io or PlantUML block of its own, then rebuild the container. The `--shm-size=1g` element does reach it, through the U4 `runArgs` merge.

**Claude Code version pin (the image must not freeze an old CLI):** `devcontainer.json` passes `CLAUDE_CODE_VERSION` as a concrete `X.Y.Z` build arg, never `latest`. The Dockerfile installs it with `npm install -g @anthropic-ai/claude-code@${CLAUDE_CODE_VERSION}`, and because that `RUN` line never changes, Docker caches the layer: a floating tag is resolved once, at the first build, and every later build silently reuses it. A container 24 releases behind npm then fails every Ralph iteration with `Claude Code X.Y.Z does not support this model; version … or newer is required`, while the image looks freshly rebuilt. With a pin, the version is in the diff, and bumping it re-runs the npm step on the next build. `Dockerfile.base` declares the `ARG` with **no default**, immediately before `LABEL dev.ralph.claude-code-version` and the npm step rather than at the top of the stage: a changed `ARG` value misses the cache for every `RUN` after its declaration, referenced or not, so declaring it early would rebuild the whole image on every bump. Declared late, a bump re-runs the npm step and the layers after it, nothing before it. Its npm step fails the build on anything that is not `X.Y.Z` (empty, `latest`, `next`), then checks `claude --version` against the pin; it also stamps the pin as the image label `dev.ralph.claude-code-version`.

- **Bump:** set the value to `npm view @anthropic-ai/claude-code version`, commit, then rebuild the image — a plain build (`devcontainer build --workspace-folder .`, or recreating the container with `--rebuild` / `rebuild=true`) is enough, because the new value already misses the cache; `--no-cache` is only for forcing a refresh without an input change.
- **What the next build installs** (no container needed): `grep '"CLAUDE_CODE_VERSION"' .devcontainer/devcontainer.json`
- **What a built image carries** (no container needed): `docker image inspect --format '{{ index .Config.Labels "dev.ralph.claude-code-version" }}' <image>` — devcontainer images are named `vsc-<folder>-<hash>`; list them with `docker images 'vsc-*'`.
- **`--remove-existing-container` does NOT refresh the image.** It (like `--rebuild`, `/ralph-run rebuild=true`, and "Rebuild Container") recreates the *container*; the image layers come from the build cache, and any layer whose inputs did not change is reused as-is. To force a fresh image regardless of inputs, run `devcontainer build --workspace-folder . --no-cache`, then recreate the container.

**backlog.md version pin (Ralph's task CLI must not move under it):** `devcontainer.json` also passes `BACKLOG_MD_VERSION` (`1.57.4`), a concrete `X.Y.Z`, next to `CLAUDE_CODE_VERSION`, and the same npm step installs `backlog.md@${BACKLOG_MD_VERSION}`. A bare `backlog.md` is resolved whenever that step re-runs — a Claude Code bump, any edit to the `RUN` line, `--no-cache` — so an image rebuilt for an unrelated reason picks up whatever npm has, such as backlog.md 2.0.0, whose `task view --plain`, `task edit -a` and `init` behave differently from what Ralph's `backlog` calls expect. `Dockerfile.base` declares `ARG BACKLOG_MD_VERSION` with **no default** right after `ARG CLAUDE_CODE_VERSION`, stamps `LABEL dev.ralph.backlog-md-version`, refuses a value that is not `X.Y.Z` in the same guarded `RUN`, and checks `backlog --version` against the pin. Both `ARG`s sit directly above the npm `RUN` with no `RUN` between them, so a bump of either re-runs that step (reinstalling both tools) and nothing before it.

- **Bump:** only to a backlog.md release this Ralph version supports; commit, then rebuild the image as for Claude Code.
- **What the next build installs** (no container needed): `grep '"BACKLOG_MD_VERSION"' .devcontainer/devcontainer.json`
- **What a built image carries** (no container needed): `docker image inspect --format '{{ index .Config.Labels "dev.ralph.backlog-md-version" }}' <image>`

**uv version pin (the orchestrator's own toolchain must not freeze):** `devcontainer.json` also passes `UV_VERSION` as a concrete `X.Y.Z` build arg. uv is what runs the orchestrator (`ralph.sh` ends in `exec uv run …`), what installs the interpreter (`uv python install 3.14`), and what executes every PEP 723 script, so a frozen copy surfaces as a confusing resolver or interpreter-download error rather than as an obvious stale-tool message. `COPY --from` **cannot** expand a build arg — Docker fails with `variable expansion is not supported for --from` — so `Dockerfile.base` declares `ARG UV_VERSION` before the first `FROM` (it has to be global: `Dockerfile.lang.go` contributes its own `FROM`), pulls the binary through `FROM ghcr.io/astral-sh/uv:${UV_VERSION} AS uv-bin`, and copies it once with `COPY --from=uv-bin /uv /usr/local/bin/uv`. uv is copied in the base for **every** language, so no `Dockerfile.install.*` fragment may add a second one. The `ARG` has **no default** on purpose: an unset value makes the stage reference invalid and the build fails at stage 0, which is louder and earlier than a floating tag. BuildKit warns `InvalidDefaultArgInFrom` because of that missing default — the warning is expected; do not silence it by adding one, which would reintroduce the silent float and put the pin in a second place that drifts.

- **Bump:** set the value to a uv release, commit, then rebuild the image — the changed value points the `uv-bin` stage at a different image, so the copy layer misses the cache.
- **What the next build installs** (no container needed): `grep '"UV_VERSION"' .devcontainer/devcontainer.json`
- **What a built image carries** (no container needed): `docker image inspect --format '{{ index .Config.Labels "dev.ralph.uv-version" }}' <image>`
- **A plain `docker build` now needs the arg.** Without `--build-arg UV_VERSION=<X.Y.Z>` the stage reference is `ghcr.io/astral-sh/uv:` and Docker fails with an opaque `invalid reference format`. The `devcontainer` CLI supplies it from `devcontainer.json`, so the normal path is unaffected.

**Host MCP gateway slot (optional):** the template also ships a neutral, service-agnostic "host MCP gateway" slot so MCP-dependent phases can run with `devcontainer=true` (sandbox isolation intact) instead of falling back to `devcontainer=false`. Inside the container `localhost` points at the container, so a gateway published on the host is unreachable by that name; the host is reachable at `host.docker.internal`, and `init-firewall.sh` already permits that container→host egress (same path as the `host.docker.internal:3128` Squid proxy). The template forwards two neutral vars — `MCP_GATEWAY_HOST` (a `containerEnv` constant, `host.docker.internal`) and `MCP_GATEWAY_TOKEN` (the name-only runArgs entry `--env=MCP_GATEWAY_TOKEN`, next to `--env=CLAUDE_CODE_OAUTH_TOKEN` and for the same reason: as a `containerEnv` entry its value would sit on the long-lived `docker run` command line in the host's `ps`) — and appends `host.docker.internal` to `NO_PROXY` so the MCP client connects **directly** to the host gateway instead of routing through Squid (which is not configured to reach it). Ralph ships only this reachability plumbing; the specific gateway (its port and path) stays in the project's own `.mcp.json`. Ralph never names the service. If the project has no host MCP gateway, ignore this — the token stays unset, `MCP_GATEWAY_HOST` goes unused, and nothing else changes. Tell the user:

1. **Export the gateway token from the shell's always-sourced env file** (same gotcha as the OAuth token above): zsh users add the export to `~/.zshenv` — NOT `~/.zshrc`, which is interactive-only, so non-interactive Ralph launches would see an empty value. bash users use the equivalent always-sourced env file.

   ```sh
   export MCP_GATEWAY_TOKEN="<your host gateway token>"
   ```

2. **Point `.mcp.json` at the slot** so a single file resolves correctly both on the host and inside the container. Use `${MCP_GATEWAY_HOST:-localhost}` for the host (→ `localhost` on the host, `host.docker.internal` in-container) and `Bearer ${MCP_GATEWAY_TOKEN}` for auth:

   ```json
   {
     "mcpServers": {
       "<name>": {
         "type": "http",
         "url": "http://${MCP_GATEWAY_HOST:-localhost}:<port>/<path>",
         "headers": { "Authorization": "Bearer ${MCP_GATEWAY_TOKEN}" }
       }
     }
   }
   ```

**Graceful degradation:** when the host shell does not export `MCP_GATEWAY_TOKEN`, `--env=MCP_GATEWAY_TOKEN` leaves the variable unset in the container and the container starts unaffected — a server that needs the token cannot authenticate (Claude Code may also warn that `${MCP_GATEWAY_TOKEN}` is unset), exactly like the OAuth-token path. `MCP_GATEWAY_HOST` is a constant, so the reachability wiring is inert until a `.mcp.json` actually references it.

> **`host.docker.internal` on every runtime:** the template's `runArgs` carry `--add-host=host.docker.internal:host-gateway`, so the name resolves to the host whatever the engine: Docker Desktop's host, colima's Mac (the same address colima's DNS already returns), and on a plain Linux Docker Engine — which does not define the name itself — the bridge gateway, i.e. the Linux host. Upgrade U4 adds the element to an existing project's `runArgs` while keeping the project's own. **Linux-host prerequisite:** the mapping only makes the host reachable; a Linux host must still serve the Squid proxy on port 3128, reachable from the docker bridge (bound to the `docker0` gateway address or `0.0.0.0`, not just `127.0.0.1`). Without it `postStartCommand`'s `init-firewall.sh` cannot fetch the GitHub ranges through the proxy and `devcontainer up` fails.

### 3.7a `.claude/settings.local.json` and the user settings
Init copies **no guard scripts and no common allow rules**. The Claude guards ship in the plugin (`plugins/ralph/hooks/`) and act once Step 3.11 writes the marker.

Read `templates/claude/settings.local.json` → write to `.claude/settings.local.json`. It holds only the project's own rules — the `Skill(...)` rules for the Ralph skills.

The common rules live in the plugin's `user-settings.json` fragment, which belongs in the user settings file, `${CLAUDE_CONFIG_DIR:-$HOME/.claude}/settings.json`. A plugin cannot ship allow rules itself. The fragment holds the 46 `Bash(...)` rules, `ScheduleWakeup`, the empty `attribution` trailers and the `sandbox` switch. Tell the user which file this edits, and ask before merging the fragment in:

```bash
bash ${CLAUDE_PLUGIN_ROOT}/skills/ralph-run/scripts/merge-user-settings.sh "${CLAUDE_CONFIG_DIR:-$HOME/.claude}/settings.json"
```

The merge appends missing allow rules and keys, keeps every other key, never overwrites a value, prints one `added:` line per entry it wrote and reports a differing value on stderr as `differs:`. A rerun adds nothing. When the user declines — for example because configuration management owns that file — skip it: the `/ralph-run` preflight warns with the exact entries the user settings lack until they are there.

**No allow-rule is seeded for the plugin helper scripts** (ralph-run `preflight.sh` / `wait-heartbeat.sh`, ralph-status `utc-to-moscow.sh`). The skills invoke them as `bash ${CLAUDE_PLUGIN_ROOT}/...`, and on Claude Code 2.1.280 sandbox auto-allow (`autoAllowBashIfSandboxed`, set by the plugin's `user-settings.json` fragment in the user settings) approves every one of those calls without a prompt — measured in TASK-254, including the older two-line `utc_iso=` snippet. A host measured prompting on every launch and watch tick ran 2.1.274; the fix there is upgrading Claude Code, not the allowlist. Do not add a helper rule — every shape is unacceptable (measured on 2.1.280 with the sandbox off):

| Rule | Why not |
|---|---|
| `Bash(bash <claude-dir>/plugins/cache/dddpaul-ralph/ralph/*)` | matches, but a bare `*` crosses `/`: it auto-allows `bash` on every file in every cached plugin version (ralph.sh templates, patchers, the firewall script) and possibly on `ralph/../...` paths. That is an over-broad `Bash(bash:*)` in all but name: it lets the agent run any script under the plugin cache without a prompt |
| `Bash(bash <claude-dir>/plugins/cache/dddpaul-ralph/ralph/:*)` | does not match — `:*` is a word-boundary prefix and cannot end mid-path |
| `Bash(bash <claude-dir>/.../ralph/*/skills/.../utc-to-moscow.sh:*)` | does not match — mid-pattern wildcard |
| `Bash(bash <claude-dir>/.../ralph/0.8.1/skills/.../utc-to-moscow.sh:*)` | matches, but dies at the next plugin bump — how earlier version-pinned rules went dead |

A rule written with `$HOME` would not match either: the matcher compares literal text and never expands variables (TASK-126).

The ralph-status and ralph-status-watch skills call `utc-to-moscow.sh` as a single `bash` command with the timestamp inlined, not behind a `VAR=` assignment. The upstream auto-allow defect (Claude Code changelog, fixed in 2.1.285) concerned inline scripts containing `=`, so the single-command shape stays clear of it on any version.

Nothing here activates a guard: the plugin's guards stay inert until Step 3.11 writes the `.claude/ralph.json` marker. See Step 3.11 for the deferred activation rationale.

### 3.7b Merge pptx helper rules into `settings.local.json` (Documentation / Mixed only)

**Gate:** run this sub-step **only when `project_type ∈ {Documentation, Mixed}`** (Q0 answer B or C). For **Code-only** projects (Q0 answer A), skip entirely — print `[skip] 3.7b pptx helper rules (Code-only project)` and proceed to Step 3.8. This gate is what keeps Code-only `settings.local.json` free of pptx rules.

Documentation / Mixed projects provision Obsidian + devcontainer support for presentation work (Step 3.9). The `example-skills:pptx` skill body shells out to two commands not covered by the template allowlist:

- `python scripts/office/soffice.py` — LibreOffice headless conversion
- `pdftoppm` — PDF → image rasterization

Without these rules, every pptx conversion in a Documentation/Mixed project trips a permission prompt. Add these two **narrow-form** rules if not already present. The path-narrowed `python scripts/office/soffice.py` form is deliberate — a blanket `Bash(python:*)` is too broad.

- `Bash(python scripts/office/soffice.py:*)`
- `Bash(pdftoppm:*)`

Use `jq` for the idempotent merge (the `+ unique` pattern means re-running init never duplicates rules):
```bash
PPTX1='Bash(python scripts/office/soffice.py:*)'
PPTX2='Bash(pdftoppm:*)'
jq --arg p1 "$PPTX1" --arg p2 "$PPTX2" \
  '.permissions.allow = ((.permissions.allow // []) + [$p1, $p2] | unique)' \
  .claude/settings.local.json > .claude/settings.local.json.tmp \
  && mv .claude/settings.local.json.tmp .claude/settings.local.json
```

Both rules use single-quoted bash strings: there is no `$HOME` to expand, so the literal characters must be preserved verbatim.

### 3.8 `.claude/brainstorm-rules.md`
Read `templates/claude/brainstorm-rules.md` → write to `.claude/brainstorm-rules.md`. Skip if file already exists (same skip-if-exists policy as other init files in Step 3).

The template ships with Ralph-managed sections (Save Design Conclusions Case A/B + Phase 4 Override) above a literal `## Project additions` heading. On upgrade, content above the heading is regenerated from the template; content from `## Project additions` onward is preserved verbatim (see U4 special-merge for the algorithm).

### 3.9 `.obsidian/` config (only if project type is Documentation or Mixed)
Copy Obsidian configuration from templates:

- `templates/obsidian/app.json` → `.obsidian/app.json`
- `templates/obsidian/hotkeys.json` → `.obsidian/hotkeys.json`
- `templates/obsidian/snippets/wide-tables.css` → `.obsidian/snippets/wide-tables.css`

These are local defaults, not shared files: Obsidian rewrites `app.json` whenever a setting changes, and a tracked copy would leave uncommitted changes every time the vault is opened. So the whole folder is ignored. A fresh clone then has no `.obsidian/`, and `docs_rules=on` in `.claude/task-reviewer.conf` is what marks the project as Documentation / Mixed there: the `task-reviewer` agent applies the shared docs rules by it, and Upgrade Mode recognises the project by it.

After copying the three files, run:

```bash
bash ${CLAUDE_PLUGIN_ROOT}/skills/ralph-init/scripts/docs-project.sh apply .
```

It appends this block to `.gitignore`, unless a line already ignores the whole folder:
```
# Obsidian (local settings: Obsidian rewrites them whenever one changes)
.obsidian/
```

It also adds `docs_rules=on` to `.claude/task-reviewer.conf`, creating the file when needed, unless the file already has a `docs_rules` line; every other line is kept. When git ignores that file, it appends `!.claude/task-reviewer.conf` to `.gitignore` as well. Relay a `WARN` if it prints one. Exit 2 is a usage or read error — stop and report it.

### 3.10 Verify `settings.local.json` pptx helper rules landed (Documentation / Mixed only)

The ralph-run and ralph-status helper scripts get no seeded rule (Step 3.7a), so there is nothing to verify for them here.

The only rules this step checks are the two **pptx helper** rules from Step 3.7b, which apply to **Documentation / Mixed** projects. Verify they are present and surface a `WARN` naming each missing one — this catches a silently-skipped 3.7b merge (e.g. if `jq` was missing on the host and the pipeline failed without surfacing). For **Code-only** projects the rules are intentionally absent (Step 3.7b does not run), so skip this step entirely.

```bash
# Documentation / Mixed projects only. Code-only projects skip this step —
# the pptx rules are intentionally absent there (Step 3.7b does not run).
pptx_expected=(
  'Bash(python scripts/office/soffice.py:*)'
  'Bash(pdftoppm:*)'
)
pptx_missing=()
for p in "${pptx_expected[@]}"; do
  grep -q -F "$p" .claude/settings.local.json || pptx_missing+=("$p")
done
if (( ${#pptx_missing[@]} > 0 )); then
  echo "WARN: settings.local.json missing pptx helper rules (Documentation/Mixed):"
  printf '  - %s\n' "${pptx_missing[@]}"
  echo "Re-run the jq merge from Step 3.7b to fix."
else
  echo "PASS: both pptx helper rules present in settings.local.json"
fi
```

`grep -F` matches the literal string so paths containing regex-special characters (e.g. `.`, `+`, `$`) do not cause false negatives.

### 3.11 Plugin hooks (hook activation — last act of init)
Run both parts of the migration script, in this order:

```bash
bash ${CLAUDE_PLUGIN_ROOT}/skills/ralph-init/scripts/migrate-plugin-hooks.sh tracked .
bash ${CLAUDE_PLUGIN_ROOT}/skills/ralph-init/scripts/migrate-plugin-hooks.sh clone .
```

- **`tracked`** writes the tracked ownership marker `.claude/ralph.json` with `"pluginHooks": true`, and adds `!.claude/ralph.json` to `.gitignore` if missing. From then on the plugin's hooks enforce every Ralph guard in this project: `master-branch-guard`, the commit-message and commit-prefix guards, the naming and notes guards and `task-validator`. On a fresh project there are no legacy copies or `settings.json` entries for it to remove.
- **`clone`** sets the per-clone switches in git config: `ralph.pluginHooks true`, `ralph.jq`, `ralph.projectPath`, and `ralph.claudeConfigDir` when the config dir is not `$HOME/.claude`. It installs the fixed shim (`templates/shims/git-hook`) as pre-commit, commit-msg and post-commit in the directory `git rev-parse --git-path hooks` returns. With `ralph.pluginHooks` true, pre-commit and commit-msg block — naming `--no-verify` — when the plugin cannot be resolved.

Neither part commits. `clone` runs on the host only: with `DEVCONTAINER=true` it exits 1 and writes nothing, because the container shares the host's `.git/config` and would record `/workspace` and the container's `jq` as this clone's settings. It replaces a git hook that is an unedited copy of any body ralph-init has ever shipped, or an earlier version of the shim (listed by sha256 in `scripts/shipped-git-hooks.sha256`). It exits 1 before writing anything when a git hook it would replace already exists and matches none of them — a hook of the project's own. Relay its message. It names the two ways out: accept the hook with `managed-file-drift.sh accept`, so that it is kept as `<name>.local` and the shim runs it first; or delete it. When an accepted hook is a modified copy of the plugin body, `clone` still keeps it but warns that it repeats the body: relay that the user should cut `<name>.local` down to the project's own lines. Then rerun `clone`. Exit 2 is a usage or read error (for example `jq` not found): stop and report it.

The marker is what *activates* the guards, so it is written last. Writing it activates `master-branch-guard` and the other PreToolUse guards mid-session. Deferring it until after every other Step 3.x template write means subsequent steps (including 3.9's `.obsidian/*` writes on `master`) cannot self-block on a guard this same `/ralph-init` invocation just switched on. The invariant for future template-write steps is durable: **hook activation is the last act of init.** Rationale walked end-to-end in `design/ralph-init-hook-ordering-brainstorm.md` (Options A–E, Q1–Q5, addendum 2026-06-13); the plugin-delivered design is in `design/plugin-delivered-project-files-prd.md`.

**Shared backlog (only if the user said Yes to Q5).** After both migration parts, install the tracked project shim, write the opt-in into the marker, and run `enable` in this clone. `<checks>` is the Q5 checks command, or empty, with each `'` in it written as `'\''`; `<holder>` is the Q5 holder:

```sh
mkdir -p scripts
cp ${CLAUDE_PLUGIN_ROOT}/skills/ralph-init/templates/shims/shared-backlog.sh scripts/shared-backlog.sh
chmod +x scripts/shared-backlog.sh
jq --arg checks '<checks>' '.sharedBacklog = true | if $checks == "" then . else .checks = $checks end' \
  .claude/ralph.json > .claude/ralph.json.tmp && mv .claude/ralph.json.tmp .claude/ralph.json
bash scripts/shared-backlog.sh enable --holder <holder>
```

`scripts/shared-backlog.sh` is a fixed shim: it resolves the installed plugin through the same registry resolver as the git hook shims and execs the plugin's `scripts/shared-backlog.sh`, so it is never edited. `enable` requires `"sharedBacklog": true` in the marker, saves `<holder>` as `git config ralph.holder` (without `--holder` it keeps an existing `ralph.holder`, else asks once on a terminal), installs the plugin shim as pre-push (an existing pre-push hook is kept as `pre-push.local`) and sets the trusted switch `ralph.sharedBacklog true`. Only `shared-backlog.sh disable` (or the user) clears the switch; the clone migration never sets it, and a commit that changes the marker does not change it. When `enable` exits 1 (for example a differing `pre-push.local`), it has written nothing: relay the message.

With the switch on, the clone runs the protocol through `scripts/shared-backlog.sh`: `sync`, `claim N` and `release N` (push a task's holder), `create` (allocate a task ID on origin), `integrate` (merge origin, check for duplicate IDs, run `checks`, push), `check-dupes`, `renumber`, and `run-lock` / `run-unlock` / `unlock`; `--help` lists them. Ralph runs `claim` before and `integrate` after each iteration. `bash scripts/shared-backlog.sh disable` turns the clone off again; the README section "Shared backlog across hosts" describes the protocol.

**Second host.** The marker is committed with the rest of the scaffold. Another clone of the project — on a second host, say — needs only the per-clone part after `git pull`: `migrate-plugin-hooks.sh clone`, and, when the marker sets `"sharedBacklog": true`, `bash scripts/shared-backlog.sh enable --holder <that host's holder>`.

---

## Step 4: Summary

```
Ralph initialized successfully!

Files created:
  ralph.sh              - Main autonomous loop script (supports claude, opencode)
  refine.sh             - Adversarial author-reviewer refinement loop (ralph-refine)
  CLAUDE.md             - Agent instructions for Claude Code
  .git/hooks/post-commit - Plugin shim: commit hash tracking for tasks
  .git/hooks/commit-msg  - Plugin shim: forbidden trailer/heading guard
  .git/hooks/pre-commit  - Plugin shim: filename-length (125-byte) + Unicode NFC/NFD guards
  .gitignore            - Updated with Ralph entries
  backlog/              - Backlog initialized
  .claude/ralph.json         - Plugin-hooks marker (the plugin's guards enforce here;
                               "sharedBacklog" and "checks" if the user opted in)
  scripts/shared-backlog.sh  - (if opted in) Shim for the plugin's shared-backlog script
  .git/hooks/pre-push        - (if opted in) Plugin shim, installed by shared-backlog.sh enable
  .claude/settings.local.json - The project's own Skill(...) permissions
  git config ralph.*         - Per-clone switches (not committed; a second clone runs
                               migrate-plugin-hooks.sh clone after git pull)
  .claude/brainstorm-rules.md - Phase 3/4 brainstorm rules (section-aware merge on upgrade)
  .devcontainer/        - (if applicable) Sandboxed execution environment
  .obsidian/            - (if Documentation/Mixed) Obsidian defaults, local (ignored by git)
  .claude/task-reviewer.conf - (if Documentation/Mixed) docs_rules=on: shared docs review rules

Usage:
  ./ralph.sh --tool claude       # Run with Claude Code (default)
  ./ralph.sh --tool opencode     # Run with opencode

Error handling options:
  --on-error stop|continue|retry  # Error behavior (default: stop)
  --retry-count N                 # Retries for --on-error=retry (default: 2)
  --log-file path                 # Log errors to file

Next steps:
  1. Review and customize CLAUDE.md (especially ## Project-Specific)
  2. Create a PRD:  /ralph-prd
  3. Convert to tasks:  /ralph-backlog
  4. Run Ralph:  ./ralph.sh --tool claude
                 ./ralph.sh --tool opencode
  5. Receive a planned task from another Ralph project: have the source
     project run /ralph-handoff against this project's path. The handoff
     drops a self-contained task in this repo's backlog/ (status To Do)
     with a Source: line and a Before-starting validation checklist. To
     accept, type in this session: "check new task TASK-NNN — do you
     understand, can you run it?"
```

---

## Verification: zero-prompt smoke test

Run this manual smoke test once after any change to the init permission flow. It confirms a fresh scaffold launches Ralph with **zero permission prompts except the single devcontainer sandbox bypass** — the property this init flow exists to guarantee. It exercises the real Claude Code permission matcher, which the Python unit tests cannot.

**Why no seeded rule is needed:** the user settings hold the plugin fragment (Step 3.7a), which sets `sandbox.enabled: true` and `autoAllowBashIfSandboxed: true`, and on Claude Code 2.1.280 sandbox auto-allow approves the ralph-run / ralph-status helpers without a prompt (TASK-254). Run this test on the Claude Code version you ship with. On older builds (2.1.274 was measured prompting) the fix is upgrading Claude Code, not seeding a rule — Step 3.7a lists why every rule shape is unacceptable.

**Setup — scaffold a throwaway project:**

1. In an empty git repo (`git init`), install the ralph plugin, then run `/ralph-init` and answer **Code-only** (Q0 → A) with the devcontainer **enabled**. Code-only skips Step 3.7b, so the scaffold carries **no** pptx rules and **no** `.claude/skills` narrow rules — only the template's `Skill(...)` rules. Merge the fragment into the user settings when Step 3.7a asks.
2. Confirm the scaffold is clean:
   ```bash
   # Expect NO output: no helper rules of any shape (pre-marketplace
   # .claude/skills rules or plugin-cache rules).
   grep -nE '\.claude/skills/ralph|plugins/cache/' .claude/settings.local.json
   # Expect { "enabled": true, "autoAllowBashIfSandboxed": true }.
   jq -c '.sandbox' "${CLAUDE_CONFIG_DIR:-$HOME/.claude}/settings.json"
   ```
3. Create one trivial task so `/ralph-run` has something to launch: `backlog task create "smoke" -d "noop"`.

**Exercise — from an interactive Claude Code session in that project, run:**

```
/ralph-run tasks=1 watch=5m devcontainer=true
```

**Expected result — exactly one prompt:**

- ✅ **Preflight** (`bash ${CLAUDE_PLUGIN_ROOT}/skills/ralph-run/scripts/preflight.sh …`) — no prompt. Sandbox auto-allow covers it (Claude Code 2.1.280; TASK-254).
- ✅ **Heartbeat wait** (`bash ${CLAUDE_PLUGIN_ROOT}/skills/ralph-run/scripts/wait-heartbeat.sh && rm -f backlog/.ralph-launch.log`) — no prompt. The helper and the trailing `rm` (which only touches `backlog/.ralph-launch.log` inside the workspace) are both sandbox-covered.
- ✅ **ralph-status `utc-to-moscow.sh`** (fired by `watch`) — no prompt. Sandbox-covered; the skill invokes it as a single `bash` command with no `VAR=` assignment in front.
- ✅ **backlog / git / jq** helpers — no prompt. Covered by the fragment's allow rules in the user settings.
- ⚠️ **Launch** (`nohup "${RALPH_CMD[@]}" > backlog/.ralph-launch.log 2>&1 & disown`) — **one** prompt. ralph-run Step 4 sets `dangerouslyDisableSandbox: true` on this call so the orchestrator gets full OS access (mktemp, /dev/fd, tee, docker); disabling the sandbox always prompts. This is the expected devcontainer bypass and the only prompt allowed to appear.

If a helper prompts, check the Claude Code version first: builds before 2.1.280 may not auto-allow it, and the fix is upgrading. Then check that the invocation leads with `bash ${CLAUDE_PLUGIN_ROOT}/…` with no assignment in front, and that the helper is still read-only and workspace-confined. Do not add a helper allow-rule — Step 3.7a explains why every shape is either too broad (a bare `*` crosses `/` and auto-allows `bash` on every cached plugin file) or dies at the next plugin upgrade.

---

## Upgrade Mode

Activated when the user says `upgrade ralph`, `ralph upgrade`, `update ralph files`, or passes `--upgrade`. This flow updates existing Ralph infrastructure files to the latest template versions without losing project-specific customizations.

**This is a separate flow from init.** Do not run init steps. Do not ask clarifying questions (Q0–Q4). The upgrade flow reads existing files, compares them against templates, and offers to update outdated ones.

**Documentation / Mixed on upgrade.** There is no Q0 answer here, so every step below that applies to Documentation / Mixed projects only uses one check: `bash ${CLAUDE_PLUGIN_ROOT}/skills/ralph-init/scripts/docs-project.sh detect .`. Exit 0 means Documentation / Mixed: `.obsidian/` exists, or the last `docs_rules` line in `.claude/task-reviewer.conf` is `docs_rules=on`. Exit 1 means neither; exit 2 is a usage or read error — stop and report it. Never test for the folder alone: it is ignored by git, so a fresh clone lacks it.

---

### U1: Preflight

Run the same checks as Step 1:

```bash
git rev-parse --git-dir    # Must be a git repo
command -v backlog          # Must have backlog CLI
```

**Additionally verify** that Ralph was previously initialized — at least one of these must exist:
- `ralph.sh` in the project root
- `CLAUDE.md` in the project root

If neither exists, tell the user: "Ralph has not been initialized in this project. Run `/ralph-init` first." and stop.

---

### U1.5: Branch Safety

Refuse to proceed with the upgrade flow when the user is on `master` (or a detached HEAD). Upgrade-mode U4 overwrites root-level files — `ralph.sh`, `CLAUDE.md`, `.devcontainer/*` — none of which are in the master-branch-guard exempt list, and its plugin-hooks migration changes tracked files that must be committed on a branch. If the hook is already installed (which it will be after a prior init), every U4 write is denied. The fix is to require a task branch before upgrade can begin.

Run:

```bash
branch=$(git rev-parse --abbrev-ref HEAD 2>/dev/null)
```

- **If `branch` is `master` or `HEAD`** (the latter indicates detached HEAD): print the refusal message verbatim and **stop**. Do NOT read any files, do NOT proceed to U1.6 or U2.

  ```
  BLOCKED: ralph upgrade refuses to run on master (or detached HEAD).
  Upgrade overwrites root-level files (ralph.sh, CLAUDE.md, .git/hooks/*,
  .devcontainer/*) that master-branch-guard denies on master.
  Create a task branch first, then re-invoke upgrade:

    git checkout -b task-<id>-ralph-upgrade master

  See design/ralph-init-hook-ordering-brainstorm.md (Q4) for rationale.
  ```

- **Otherwise** (any non-master, non-detached branch): proceed silently to U1.6.

This step fires before any file reads, so a refusal has no side effects.

---

### U1.6: Legacy File Migration

Detect PRD and brainstorm files created before the `design/` convention (TASK-102) and offer to relocate them.

**This step is silent when no legacy files exist** — print nothing, proceed directly to U1.7.

1. Glob for `tasks/prd-*.md` and `tasks/brainstorm-*.md`.
2. If no matches, skip silently to U1.7.
3. If matches exist, ensure `design/` directory exists (`mkdir -p design`).
4. For each matched file, extract `<name>` from the filename pattern and propose the move:

   - `tasks/prd-<name>.md` → `design/<name>-prd.md`
   - `tasks/brainstorm-<name>.md` → `design/<name>-brainstorm.md`

   Print:
   ```
   Detected legacy PRD at tasks/prd-<name>.md. Move to design/<name>-prd.md? [y/N]
   ```
   (or the brainstorm equivalent)

   - On **y**: run `git mv tasks/prd-<name>.md design/<name>-prd.md`, print `  moved`.
   - On **N** (default): leave the file alone, print `  skipped (user)`.

5. After processing all files, print a one-line summary: `Legacy migration: <moved> moved, <skipped> skipped.`

---

### U1.7: Legacy Shared Reviewer Rules Copy

Earlier ralph-init versions wrote the shared `R-DOCS-*` rules into Documentation / Mixed projects as `.claude/task-reviewer-rules.docs.md` and overwrote it on every upgrade. The `task-reviewer` agent now reads those rules from the plugin and never this copy, so the file is inert: upgrade no longer writes it, checks it or lists it in the status table. A project that keeps it is unaffected at review time. A copy that is still there may be pristine, an older shipped version or carry local edits, so it is reported and removed only when the operator agrees — never unconditionally.

**This step is silent when the file does not exist** — print nothing, proceed directly to U2.

1. Run `bash ${CLAUDE_PLUGIN_ROOT}/skills/ralph-init/scripts/legacy-docs-rules.sh check .`. Exit 0 (no output) means there is no copy — skip silently to U2. Exit 2 is a usage or read error — stop and report it.
2. On exit 1, print its output line, which says whether the copy matches the rules shipped in the installed plugin or differs from them, then ask:
   ```
   .claude/task-reviewer-rules.docs.md is no longer read by the task-reviewer agent. Remove it? [y/N]
   ```
   When it differs, show `diff -u` against `${CLAUDE_PLUGIN_ROOT}/skills/ralph-init/rules/task-reviewer-rules.docs.md` before asking, so the owner sees any local edits first — project rules belong in `.claude/task-reviewer-rules.md`.
3. Pass the answer through verbatim: `bash ${CLAUDE_PLUGIN_ROOT}/skills/ralph-init/scripts/legacy-docs-rules.sh retire . '<answer>'`. It removes the file only for `y` / `yes` and keeps it for anything else, the empty answer included. Carry its output into the U5 summary as `.claude/task-reviewer-rules.docs.md  removed (legacy)` or `kept (legacy, user)`.

The removal is an unstaged deletion when the file was committed; the `!.claude/task-reviewer-rules.docs.md` re-include line older versions appended to `.gitignore` stays (`.gitignore` is append-only) and is harmless.

---

### U2: Build File Status Table

**The plugin-hooks migration state comes first.** Projects bootstrapped before the plugin shipped the guards carry legacy copies of the guards, the git hooks and the common allow rules. U4 migrates them once with `migrate-plugin-hooks.sh`. The drift script below reads the marker `.claude/ralph.json` and the clone's `ralph.pluginHooks` switch, and compares each file against what that state expects. Report the state in the table as one more line:

- **`plugin hooks`** — **current** when `.claude/ralph.json` sets `"pluginHooks": true` and `git config --bool ralph.pluginHooks` is `true`. **missing** (not migrated) when neither is set. **outdated** (partially migrated) when only one of them is set, or when the drift script reports a `legacy copy`. The `/ralph-run` preflight reports the same three states.

Compare each managed file against its current template by running `bash ${CLAUDE_PLUGIN_ROOT}/skills/ralph-init/scripts/managed-file-drift.sh check .` — the same script `/ralph-run`'s preflight runs before every loop, so upgrade and preflight report drift from one implementation. It prints one `<path>: outdated` or `<path>: missing` line per file below that is behind (`.claude/hooks/` per hook script) and exits 1, or exits 0 with no output; every file it does not name is **current**, or **skipped** under the gates below. Exit 2 is a usage or read error — stop and report it. Its file list is pinned against this list by `tests/python/test_managed_file_drift.py`, so a managed file added here must be added to the script's table as well. Assign one status per file:

| Status | Meaning |
|---|---|
| **current** | File exists and matches the template |
| **outdated** | File exists but differs from the template |
| **missing** | File does not exist (would be created) |
| **skipped** | File is excluded from upgrade checks |

**Files to check:**

1. **`ralph.sh`** — exact content match against `templates/root/ralph.sh`
2. **`refine.sh`** — exact content match against `templates/root/refine.sh`
3. **`CLAUDE.md`** — compare only lines **above** the `## Project-Specific` heading against the same region in `templates/root/CLAUDE.md`. Everything from `## Project-Specific` down (including conventions) is the project block and must never be touched. **The only exception** is one sentence that the docs conventions shipped by mistake (the pre-TASK-354 "Headings are in English (naming-guard); …"; `naming-guard.sh` does not check headings). Whatever the status of the generic section, run `bash ${CLAUDE_PLUGIN_ROOT}/skills/ralph-init/scripts/english-headings-sentence.sh check CLAUDE.md` when the file exists. Exit 0 adds nothing to the table: the sentence is absent, already replaced, or reworded by the project, which is then left alone and not reported. Exit 1 means the exact old sentence is there: add the row `CLAUDE.md (headings sentence)` with status **outdated**, and U4 offers the replacement. Exit 2 is a read error — report it and add no row.
4. **`.git/hooks/post-commit`** — in a clone whose git config `ralph.pluginHooks` is true, exact content match against the plugin shim `templates/shims/git-hook`; otherwise (a legacy copy) against the plugin's body `${CLAUDE_PLUGIN_ROOT}/git-hooks/post-commit`. The three git hooks are read from the directory git runs hooks from (`git rev-parse --git-path hooks`: `core.hooksPath`, or the common dir's `hooks/` in a linked worktree), and are still reported and accepted as `.git/hooks/<name>`; without a `.git` directory or file they are **skipped**
5. **`.git/hooks/commit-msg`** — the same, against the shim or `${CLAUDE_PLUGIN_ROOT}/git-hooks/commit-msg`
6. **`.git/hooks/pre-commit`** — the same, against the shim or `${CLAUDE_PLUGIN_ROOT}/git-hooks/pre-commit` (125-byte filename-length guard + Unicode NFC/NFD duplicate guard, see TASK-136)
7. **`.claude/settings.json`** — always **skipped**: ralph-init ships no `settings.json`. In a project that is not migrated yet it still registers the legacy guard copies; U4's `migrate-plugin-hooks.sh tracked` removes those entries and keeps every other one.
8. **`.claude/hooks/`** — in a project that is not migrated yet, each legacy copy `.claude/hooks/<name>.sh` must match the plugin's `${CLAUDE_PLUGIN_ROOT}/hooks/<name>.sh`, for every `*-guard.sh` and `task-validator.sh`. A project whose `.claude/ralph.json` sets `"pluginHooks": true` no longer has its six Claude guard copies compared: a copy of a guard the marker does not list in `localGuards` is reported as `<path>: legacy copy`, and a local guard is the project's own. `filename-length-guard.sh` is still compared, because a clone whose pre-commit is still a legacy copy calls it.
9. **`.claude/settings.local.json`** — not compared in a migrated project: the common rules belong to the user settings there, and `migrate-plugin-hooks.sh clone` trims them. Otherwise **current** when every rule of the template's `permissions.allow` (the project's `Skill(...)` rules) is in the file's `permissions.allow` and everything else in the file equals the template as JSON. Rules the project adds to `permissions.allow` — the Step 3.7b pptx helpers U4 merges back for Documentation / Mixed projects, or the project's own — are not drift, and the order of the array does not matter. A missing template rule or any other key — the legacy `attribution` and `sandbox` keys included — is **outdated**. (Without `jq` on PATH the script falls back to an exact content match.)
10. **`.devcontainer/devcontainer.json`** — exact content match against `templates/devcontainer/devcontainer.json` once the project's own `runArgs` elements are kept (see "Project `runArgs` in `devcontainer.json`" under U4): **current** when the file equals `bash ${CLAUDE_PLUGIN_ROOT}/skills/ralph-init/scripts/merge-runargs.sh templates/devcontainer/devcontainer.json .devcontainer/devcontainer.json` byte for byte. If `.devcontainer/` directory does not exist, status is **skipped**.
11. **`.devcontainer/init-firewall.sh`** — exact content match against `templates/devcontainer/init-firewall.sh`. If `.devcontainer/` directory does not exist, status is **skipped**.
12. **`.devcontainer/Dockerfile`** — always **skipped** (assembled from fragments, cannot diff meaningfully). It is still **checked**, not silently passed over: run `bash ${CLAUDE_PLUGIN_ROOT}/skills/ralph-init/scripts/stale-runtime-copy.sh check .devcontainer/Dockerfile`. Exit 0 keeps the plain `skipped (assembled)`; exit 1 means the file still copies a foreign interpreter over `/usr/local` — status **skipped (assembled; stale runtime copy)**, and U4 offers the in-place patch. Then, independently, run `bash ${CLAUDE_PLUGIN_ROOT}/skills/ralph-init/scripts/floating-uv-copy.sh check .devcontainer/Dockerfile`. Exit 1 means uv is still copied from a floating tag (the pre-TASK-251 `COPY --from=ghcr.io/astral-sh/uv:latest`, not the `ghcr.io/astral-sh/uv:${UV_VERSION}` stage) — status **skipped (assembled; floating uv copy)**, and U4 offers the uv pin patch. This check reads the Dockerfile alone, never `devcontainer.json`'s status, so a project that declined the uv patch on an earlier run is flagged again on every later one. Two more checks run on the same file, also independently: `bash ${CLAUDE_PLUGIN_ROOT}/skills/ralph-init/scripts/early-claude-arg.sh check .devcontainer/Dockerfile` — exit 1 means `ARG CLAUDE_CODE_VERSION` is declared above other `RUN` steps in the final stage (the pre-TASK-272 layout), so every Claude Code bump rebuilds the whole image — status **skipped (assembled; early claude-code arg)**; and `bash ${CLAUDE_PLUGIN_ROOT}/skills/ralph-init/scripts/broad-sudoers-chown.sh check .devcontainer/Dockerfile` — exit 1 means the `node-firewall` sudoers grant still allows a bare `/bin/chown` (the pre-TASK-271 rule), with which `node` can take over the root-run `init-firewall.sh` and get root — status **skipped (assembled; broad sudoers chown)**. A fifth check runs on the same file, also independently: `bash ${CLAUDE_PLUGIN_ROOT}/skills/ralph-init/scripts/outdated-node-base.sh check .devcontainer/Dockerfile` — exit 1 means the devcontainer stage (the last `FROM`) is a `node:<major>` image whose major is below the shipped base's (for example `FROM node:20`, the pre-TASK-347 base, on which the pinned Claude Code warns `EBADENGINE`) — status **skipped (assembled; outdated node base)**. A sixth check runs on the same file, also independently: `bash ${CLAUDE_PLUGIN_ROOT}/skills/ralph-init/scripts/unpinned-backlog.sh check .devcontainer/Dockerfile` — exit 1 means the npm step in the devcontainer stage installs `backlog.md` with no pinned version (the pre-TASK-349 bare `backlog.md`), so the next rebuild of that step takes whatever npm has — status **skipped (assembled; unpinned backlog)**. U4 offers a patch for each. Any of the six conditions can hold at once; join them in the order claude arg, uv, runtime copy, sudoers, node base, unpinned backlog — e.g. **skipped (assembled; floating uv copy; stale runtime copy)** or **skipped (assembled; early claude-code arg; floating uv copy; broad sudoers chown; outdated node base; unpinned backlog)**. Exit 2 from any check is a read error — report it and keep the plain `skipped (assembled)`. The file is never added to the mirror registry: it is patched in place, not re-synced.
13. **`.gitignore`** — always **skipped** (append-only logic in init flow). Independently, run `bash ${CLAUDE_PLUGIN_ROOT}/skills/ralph-init/scripts/docs-project.sh check .`. Exit 0 adds nothing to the table: the project is not Documentation / Mixed, or nothing is pending. Exit 1 prints one line per pending change — `.gitignore` does not ignore the whole `.obsidian/` folder, `.claude/task-reviewer.conf` has no `docs_rules` line or is itself ignored, or files under `.obsidian/` are tracked: add the row `.obsidian/ (local settings)` with status **outdated**, and U4 handles it. Exit 2 is a usage or read error — report it and add no row.
14. **`.claude/brainstorm-rules.md`** — managed via section-aware merge: pre-heading content is regenerated from `templates/claude/brainstorm-rules.md`; the `## Project additions` heading and everything below it are preserved verbatim. Status is **current** when the pre-heading region matches the template byte-for-byte; **outdated** when it differs; **missing** when the file does not exist (would be created from template).
15. **`.devcontainer/container-settings.local.json`** — exact content match against `templates/devcontainer/container-settings.local.json`. If `.devcontainer/` directory does not exist, status is **skipped**; if the directory exists but the file does not (every project that predates this scheme), status is **missing** and U4 creates it. It must be created whenever `.devcontainer/devcontainer.json` is updated: the new mount binds this file, and a missing bind source makes Docker materialize a directory at the source path, breaking container creation.

---

### U3: Present Batch Summary

Display the status table to the user:

```
File                                         Status
────────────────────────────────────────────────────────────────────────
ralph.sh                                     outdated
refine.sh                                    outdated
CLAUDE.md (generic section)                  current
plugin hooks                                 missing (not migrated)
.git/hooks/post-commit                       outdated
.git/hooks/commit-msg                        outdated
.git/hooks/pre-commit                        outdated
.claude/settings.json                        skipped (no template)
.claude/hooks/                               outdated
.claude/settings.local.json                  outdated
.claude/brainstorm-rules.md                  outdated
.devcontainer/devcontainer.json              skipped (no .devcontainer/)
.devcontainer/init-firewall.sh               skipped (no .devcontainer/)
.devcontainer/container-settings.local.json  skipped (no .devcontainer/)
.devcontainer/Dockerfile                     skipped (assembled)
.gitignore                                   skipped (append-only)
```

**For outdated files, show details:**

- **`ralph.sh`** and **`refine.sh`**: show a plain language summary of what changed (e.g. "Template adds --model flag support and fixes timeout handling"). Read both versions and describe the meaningful differences — do not dump raw diffs for these files.
- **`plugin hooks`** when not migrated or partially migrated: say that U4 runs `migrate-plugin-hooks.sh tracked` and `clone`. After that the guards, the git hooks and the common allow rules come from the installed plugin, and a plugin update reaches them with no further upgrade.
- **`.git/hooks/*`** and **`.claude/hooks/`** in a project that is not migrated: these are legacy copies, and U4's migration replaces them; they are not overwritten. For a guard copy or a git hook that differs from the plugin's file, show `diff -u` against it — `${CLAUDE_PLUGIN_ROOT}/hooks/<name>.sh` or `${CLAUDE_PLUGIN_ROOT}/git-hooks/<name>` — because the difference may be a deliberate local change that U4 offers to keep.
- **`.claude/settings.json`** (skipped, but read it): if it registers hooks of the project's own, tell the user to convert each `command` to the `"$CLAUDE_PROJECT_DIR"/.claude/hooks/<name>.sh` form. Claude Code runs hook commands from the session's current directory, so a relative `.claude/hooks/<name>.sh` fails with "No such file or directory" after any `cd <subdir>`, and the guard is silently skipped.
- **`.claude/settings.local.json`**: show the unified diff (`diff -u`) because the project may have custom permissions the user wants to preserve.
- **`CLAUDE.md`**: show a plain language summary of what changed in the generic section (above `## Project-Specific`).
- **`CLAUDE.md (headings sentence)`** when U2 added the row: print the `check` output line and say that the sentence makes agents and the task-reviewer treat headings in the project's working language as defects. The replacement is offered separately in U4 ("Headings sentence on upgrade"); the batch answer below neither accepts nor skips it. It is pending work: when every other file is **current** or **skipped**, do not print "All Ralph files are up to date." — skip the batch question and go straight to that U4 offer.
- **`.obsidian/ (local settings)`** when U2 added the row: print the `check` output lines and say that Obsidian rewrites these files, so tracked copies leave uncommitted changes that block `shared-backlog.sh`. The step runs separately in U4 ("Obsidian folder on upgrade"); the batch answer below neither accepts nor skips it, except that **none / cancel** skips it too. It is pending work: when every other file is **current** or **skipped**, do not print "All Ralph files are up to date." — skip the batch question and go straight to that U4 step.
- **`.claude/brainstorm-rules.md`**: show a plain language summary of what changed in the Ralph-managed region (above `## Project additions`).
- **`.devcontainer/devcontainer.json`** and **`.devcontainer/init-firewall.sh`**: show a plain language summary of what changed.
- **`.devcontainer/container-settings.local.json`**: show the unified diff (`diff -u`) — it is three lines, and it is the file that decides whether the container runs with the sandbox off.
- **`.devcontainer/Dockerfile`** when U2's status includes `stale runtime copy`: print the `check` output line and say that `python3` in the image cannot start. The patch itself is offered separately in U4 ("Stale language-runtime copy on upgrade"). A stale Dockerfile counts as pending work: when every other file is **current** or **skipped**, do not print "All Ralph files are up to date." and stop — skip the batch question and go straight to that U4 offer.
- **`.devcontainer/Dockerfile`** when U2's status includes `floating uv copy`: print the `check` output line and say that uv is not pinned — any `UV_VERSION` in `devcontainer.json` has no effect until the Dockerfile uses it. The patch is offered in U4 ("uv version pin on upgrade"). This too is pending work: when every other file is **current** or **skipped**, do not print "All Ralph files are up to date." — skip the batch question and go straight to the U4 uv offer (and the stale-runtime offer after it, when both apply).
- **`.devcontainer/Dockerfile`** when U2's status includes `early claude-code arg` or `broad sudoers chown`: print the `check` output line and say what it costs — an early `ARG` rebuilds the whole image on every Claude Code bump; a broad chown grant lets `node` become root and drop the firewall. The patches are offered in U4 ("Early Claude Code ARG on upgrade", "Broad sudoers chown on upgrade"). Both are pending work in the same sense: never print "All Ralph files are up to date." while either is in the status.
- **`.devcontainer/Dockerfile`** when U2's status includes `outdated node base`: print the `check` output line and say that the base is older than the shipped `node:24-bookworm`. When its major is below 22 — the pinned Claude Code declares `engines.node >=22.0.0` — also say that the image build warns `EBADENGINE`, the CLI runs on an unsupported Node, and the next Claude Code release that relies on newer Node APIs breaks the container. The patch is offered in U4 ("Outdated Node base on upgrade"). This is pending work too: never print "All Ralph files are up to date." while it is in the status.
- **`.devcontainer/Dockerfile`** when U2's status includes `unpinned backlog`: print the `check` output line and say that backlog.md is not pinned — the next rebuild of the npm step (a Claude Code bump, `--no-cache`) installs whatever npm has, possibly a major this Ralph version does not support, and every Ralph iteration's `backlog` calls then run on it. The patch is offered in U4 ("Unpinned backlog.md on upgrade"). This is pending work too: never print "All Ralph files are up to date." while it is in the status.

If all files are **current** or **skipped** — except a Dockerfile whose status includes `early claude-code arg`, `floating uv copy`, `stale runtime copy`, `broad sudoers chown`, `outdated node base` or `unpinned backlog`, and except a `CLAUDE.md (headings sentence)` or `.obsidian/ (local settings)` row, which are pending work (see the bullets above) — print "All Ralph files are up to date." and stop.

**Then ask:**
```
Update all outdated files? Or name files to skip.
  - yes / all — update everything
  - skip <file> [<file> ...] — update all except named files
  - none / cancel — do nothing
```

---

### U4: Apply Updates

For each file the user approved:

- **`ralph.sh`**: overwrite from `templates/root/ralph.sh`, then `chmod +x`.
- **`refine.sh`**: overwrite from `templates/root/refine.sh`, then `chmod +x`.
- **Plugin hooks (`plugin hooks`, `.git/hooks/*`, `.claude/hooks/`, the legacy `.claude/settings.json` entries)** — the one-time migration. U4 does not copy a guard script, a git hook body or a common allow rule. It runs the migration script instead; the script is idempotent, so it is also how a partially migrated project is finished:
  1. **User settings.** As in Init Step 3.7a, ask before merging the plugin's fragment into `${CLAUDE_CONFIG_DIR:-$HOME/.claude}/settings.json` with `merge-user-settings.sh`. Do this first, so that step 4 can drop the common rules from `.claude/settings.local.json`; `clone` drops only the rules the user settings already hold.
  2. **Local guards.** For each managed guard copy that differs from the plugin's (U3 showed the diff), ask whether to keep it as a local guard. A local guard keeps its copy and its `settings.json` registration, and the plugin skips it. Otherwise the plugin's version takes over and the copy is deleted.
  3. **Tracked part**, once per project, on one host:

     ```bash
     bash ${CLAUDE_PLUGIN_ROOT}/skills/ralph-init/scripts/migrate-plugin-hooks.sh tracked [--local-guards <name>[,<name>...]] .
     ```

     It writes the marker first, so an interrupted run leaves the plugin guards enforcing. It merges `"pluginHooks": true` (and the `localGuards`) into an existing `.claude/ralph.json`, keeping its other keys, and adds `!.claude/ralph.json` to `.gitignore`. It removes only the managed guard entries from `.claude/settings.json`, and deletes the file only when nothing else is left in it. Then it deletes the managed guard copies that are not local guards. It keeps the project's own hook scripts and entries and `filename-length-guard.sh` (a legacy pre-commit copy still calls it). Once every clone has run the clone part, `tracked --retire-legacy` deletes that copy too; it refuses, writing nothing, while this clone's pre-commit is not the plugin shim. The `/ralph-run` preflight names the copy as removable once this clone's pre-commit is the shim.
  4. **Clone part**, once per clone:

     ```bash
     bash ${CLAUDE_PLUGIN_ROOT}/skills/ralph-init/scripts/migrate-plugin-hooks.sh clone .
     ```

     It saves the switches `ralph.jq`, `ralph.projectPath` (and `ralph.claudeConfigDir` off the default). It installs the plugin shim as pre-commit, commit-msg and post-commit, and sets `ralph.pluginHooks true`. It removes from `.claude/settings.local.json` the fragment entries the user settings already hold, and reports the ones it kept. It never sets `ralph.sharedBacklog`. Run it on the host: inside the devcontainer (`DEVCONTAINER=true`) it exits 1 and writes nothing. An unedited copy of any hook body ralph-init has shipped is replaced; a legacy hook that matches none of them stops it with exit 1 before it writes anything. Relay the message: to keep the hook, accept it (`bash ${CLAUDE_PLUGIN_ROOT}/skills/ralph-init/scripts/managed-file-drift.sh accept . .git/hooks/<name>`, appended to `.claude/managed-file-drift.accept`), so that it becomes `<name>.local` and the shim runs it first; or delete it. Then rerun. An existing `<name>.local` is never overwritten.
  5. Re-assert `git config --local core.precomposeunicode true` (idempotent) — the macOS NFD-on-write defense that goes with pre-commit.
- **Shared backlog (opt-in).** Ask Init's Q5 when `.claude/ralph.json` does not set `"sharedBacklog": true`. On Yes, run the Init Step 3.11 shared-backlog snippet (shim, marker keys, `enable`) after the plugin-hooks migration, with the same handling of an `enable` refusal. When the marker already sets it: refresh `scripts/shared-backlog.sh` from `templates/shims/shared-backlog.sh` if it differs, and when `git config --bool ralph.sharedBacklog` is not `true`, ask before running `bash scripts/shared-backlog.sh enable` — the clone may have been turned off on purpose with `disable`, so Upgrade never enables it unasked.

  Neither part commits. The tracked changes — the marker, `.gitignore`, `.claude/settings.json` and the deleted guard copies — are committed on the upgrade branch with the rest of U4 and pushed once. **A second host needs only the clone part:** after `git pull` brings the tracked part, run `migrate-plugin-hooks.sh clone .` in that clone. Running the tracked part there too would make a second, diverging commit.
- **`.claude/settings.local.json`**: never overwritten — it may still hold common rules that the user settings lack. Merge the template's rules in with the same `+ unique` pattern as Step 3.7b:

  ```bash
  jq --slurpfile t ${CLAUDE_PLUGIN_ROOT}/skills/ralph-init/templates/claude/settings.local.json \
    '.permissions.allow = ((.permissions.allow // []) + $t[0].permissions.allow | unique)' \
    .claude/settings.local.json > .claude/settings.local.json.tmp \
    && mv .claude/settings.local.json.tmp .claude/settings.local.json
  ```

  Then, **if the project is Documentation or Mixed** (`docs-project.sh detect .` exits 0), run the Step 3.7b pptx merge. User-added custom permissions in the existing `allow` array are preserved by both merges. The plugin-hooks migration above then drops the common rules the user settings hold. Once the project is migrated, U2 item 9 no longer compares this file; before that, the file is **current** only when it holds the template rules and no other key.

  That merge would also preserve **dead helper rules** from earlier versions, so strip them afterwards. Ralph seeds no helper rule any more (Step 3.7a), and both older shapes are dead: pre-marketplace rules naming `.claude/skills/ralph-run/` or `.claude/skills/ralph-status/` (in either `$HOME/...` or absolute form — those files no longer exist), and plugin-cache rules pinned to a concrete version (`.../ralph/0.1.0/skills/...` — dead at the first plugin upgrade after they were written). List them first, then remove them:

  ```bash
  dead='/\.claude/skills/ralph-(run|status)/|/plugins/cache/[^/]+/ralph/[0-9]+\.[0-9]+\.[0-9]+/'
  jq -r --arg re "$dead" '(.permissions.allow // [])[] | select(test($re))' .claude/settings.local.json
  jq --arg re "$dead" '.permissions.allow = ((.permissions.allow // []) | map(select(test($re) | not)))' \
    .claude/settings.local.json > .claude/settings.local.json.tmp \
    && mv .claude/settings.local.json.tmp .claude/settings.local.json
  ```

  Report every removed rule by name in the U5 summary (`removed dead helper rule: <rule>`), or `no dead helper rules found`. After any merge, run the Step 3.10 verification block (pptx rules, Documentation / Mixed only: `docs-project.sh detect .` exits 0) and surface any `WARN` to the user before completing the upgrade.
- **`.devcontainer/devcontainer.json`**: overwrite with the template merged with the project's own `runArgs` elements, never with the bare template:

  ```bash
  bash ${CLAUDE_PLUGIN_ROOT}/skills/ralph-init/scripts/merge-runargs.sh \
    ${CLAUDE_PLUGIN_ROOT}/skills/ralph-init/templates/devcontainer/devcontainer.json \
    .devcontainer/devcontainer.json > .devcontainer/devcontainer.json.tmp \
    && mv .devcontainer/devcontainer.json.tmp .devcontainer/devcontainer.json
  ```

  **Project `runArgs` in `devcontainer.json`:** the upgrade keeps the elements a project adds to the `runArgs` array of `.devcontainer/devcontainer.json`, and `managed-file-drift.sh` reports such a file **current** as long as it holds every `runArgs` element of the template. This is deliberate: an added element can be load-bearing — `--env=JIRA_TOKEN` is what forwards a host secret the project's own scripts need inside the container — and a bare overwrite would silently delete it. Only `runArgs` is relaxed: the merged file lists the template's elements first, then the project's extras in their original order, and every other line comes from the template, so any other edit to the file is still **outdated** and is overwritten. Keep `runArgs` on one line, as the template has it — `merge-runargs.sh` reads only a single-line array, so a multi-line one contributes nothing and its extras are lost on the overwrite. List the extras in the U5 summary (`kept project runArgs: <elements>`) so the user sees what survived. The merge cannot tell a project's own element from one an older template shipped and a newer one dropped — both read as extras and survive — so when a template release removes a `runArgs` element, say so in its release notes and remove it from the extras by hand.
- **`.devcontainer/init-firewall.sh`**: overwrite from `templates/devcontainer/init-firewall.sh`, then `chmod +x`.
- **`.devcontainer/container-settings.local.json`**: overwrite from `templates/devcontainer/container-settings.local.json`. Not executable, and it must stay at the sandbox switch alone — never merge project permissions into it (see the Init "shared `.claude`" note).
- **`CLAUDE.md` (special merge)**:
  1. Read the existing `CLAUDE.md`
  2. Find the line `## Project-Specific`
  3. Extract from that line to EOF — this is the **project block**
  4. Read `templates/root/CLAUDE.md`
  5. Take everything **above** `## Project-Specific` from the template — this is the **generic block**
  6. Write: generic block + project block (concatenated, no extra blank lines between them)
- **Headings sentence on upgrade (`CLAUDE.md`, project block):** the only exception to leaving the project block untouched, and confirm-only. Only when U2 added the `CLAUDE.md (headings sentence)` row, and after the special merge above when that ran:
  1. Run `bash ${CLAUDE_PLUGIN_ROOT}/skills/ralph-init/scripts/english-headings-sentence.sh patch CLAUDE.md > CLAUDE.md.patched`. The script only prints; it never writes `CLAUDE.md`. It replaces that one sentence and keeps every other byte.
  2. **Any exit other than 0:** delete `CLAUDE.md.patched`, show the script's stderr, leave `CLAUDE.md` untouched, and label the outcome `failed` in U5.
  3. **Exit 0:** show `diff -u CLAUDE.md CLAUDE.md.patched` and ask:

     ```
     CLAUDE.md says that document headings are in English, but no hook checks headings.
     Replace that sentence so that headings use the project's working language? [y/N]
     ```

  4. On **y**: `cat CLAUDE.md.patched > CLAUDE.md && rm CLAUDE.md.patched` (not `mv`, which would replace a symlinked `CLAUDE.md`) and label the outcome `updated` in U5. On **N** (default) or an empty answer: delete `CLAUDE.md.patched`, leave `CLAUDE.md` untouched, and label the outcome `skipped (user)`. The next upgrade run offers it again, because U2 re-derives the row from the file.
- **`.claude/brainstorm-rules.md` (special merge — section-aware)**:
  1. Read the existing `.claude/brainstorm-rules.md`.
  2. Locate the first line that exactly equals `## Project additions` (line-level exact match).
  3. **If the heading is present:** split the existing file at that line. The heading + everything below is the **user block** (preserved verbatim). Read `templates/claude/brainstorm-rules.md` and take everything **above** the same `## Project additions` heading — this is the **template block**. Write: template block + user block (concatenated, no extra blank lines between them).
  4. **If the heading is absent** (legacy file lacking the convention): one-time migration. Treat the entire existing file as user content. Write: template block (everything above `## Project additions` in the template) + the template's `## Project additions` heading + HTML comment + the existing file content appended verbatim below the heading.
  5. Write the merged result back to `.claude/brainstorm-rules.md`.
- **`.claude/task-reviewer-rules.md`** — project-owned: upgrade **never** creates, edits or overwrites it. One read-only check, Documentation / Mixed only (`docs-project.sh detect .` exits 0): early projects got `R-DOCS-1..3` copied into this file, so print a hint for every `## ` heading of the project file that also appears verbatim in the shared rules shipped in the plugin:

  ```bash
  bundle="${CLAUDE_PLUGIN_ROOT}"/skills/ralph-init/rules/task-reviewer-rules.docs.md
  if [ -f .claude/task-reviewer-rules.md ] && [ -f "$bundle" ]; then
    grep '^## ' .claude/task-reviewer-rules.md | while IFS= read -r heading; do
      if grep -Fxq -- "$heading" "$bundle"; then
        printf 'hint: .claude/task-reviewer-rules.md repeats "%s" from the shared rules shipped in the plugin; delete the duplicate from the project file\n' "$heading"
      fi
    done
  fi
  ```

  Carry every printed line into the U5 summary and change nothing — the owner deletes the duplicate. No overlap prints nothing.

**Missing files**: create from template using the same logic as the init flow (copy template, `chmod +x` where applicable).

The Ralph-owned `.devcontainer/devcontainer.json` carries the host MCP gateway slot (`MCP_GATEWAY_HOST` / the `--env=MCP_GATEWAY_TOKEN` runArgs forward + the widened `NO_PROXY`), so it upgrades through the normal U2/U4 sync above like any other managed file — no special handling. The per-consumer `.mcp.json` is handled separately in U4.5.

The same file also carries the `.venv` volume overlay, the shared-`.claude` scheme — the single-file bind of `.devcontainer/container-settings.local.json` over `/workspace/.claude/settings.local.json`, the `initializeCommand` that seeds the host file (creating `.claude` first with `mkdir -p`, so a clone without the directory no longer aborts container creation — projects scaffolded before this fix only get it through U4), and the `postCreateCommand` that grants git `safe.directory` — and the second bind of the user `~/.claude` at its own host path, `source=${localEnv:HOME}/.claude,target=${localEnv:HOME}/.claude,type=bind`, which is what makes plugin-provided agents (`task-reviewer`) resolve instead of failing with `cache-miss`, together with `"CLAUDE_CONFIG_DIR": "${localEnv:HOME}/.claude"`, which keeps what the container *writes* into the shared plugin registries readable on the host (see all three Init notes). They sync the same way — but `mounts`, `runArgs`, `containerEnv`, `initializeCommand`, and `postCreateCommand` are read **only when the container is created**, so a change to any of them takes effect on a **recreate**, never on a restart. So whenever U4 rewrites `.devcontainer/devcontainer.json`, add this to the U5 summary:

```
.devcontainer/devcontainer.json changed — run "Dev Containers: Rebuild Container"
(a restart will not pick up mount or lifecycle-hook changes). The project .claude
is now shared with the container instead of copied into a volume, so host edits
reach the container and container commits no longer revert .claude files; only
.claude/settings.local.json is overridden, from
.devcontainer/container-settings.local.json. The host ~/.claude is now bound a
second time at its own host path, and CLAUDE_CONFIG_DIR now points there
instead of at /home/node/.claude, so plugin marketplaces resolve inside the
container, the task-reviewer agent registers, and a container run no longer
writes container-only paths into the shared registries; until the container is
recreated, `claude plugin list` still reports cache-miss and Review silently
runs without the real reviewer. If an earlier container run already relocated
them, repair the host's ~/.claude/plugins/known_marketplaces.json and
installed_plugins.json once by rewriting every /home/node/.claude prefix back
to your own $HOME/.claude (the clones themselves are intact, so no re-add is
needed). CLAUDE_CODE_OAUTH_TOKEN and MCP_GATEWAY_TOKEN now reach the
container by name only (--env=NAME in runArgs) and devcontainer exec no
longer runs the user-env probe (userEnvProbe: none), so neither value
appears in the host's ps; until the container is recreated, the old
docker run still carries MCP_GATEWAY_TOKEN's value. If your host .venv was
already clobbered by an earlier container run, repair it once on the host
with:
  rm -rf .venv && uv sync
```

**Claude Code version pin on upgrade:** the template's `devcontainer.json` pins `CLAUDE_CODE_VERSION` to a concrete `X.Y.Z` (see the Init "Claude Code version pin" note). Two rules apply when U4 rewrites the file:

1. **Never downgrade.** If the project's existing `CLAUDE_CODE_VERSION` is a concrete version **newer** than the template's, keep the project's value in the rewritten file and say so in the U5 summary. An older project value or `latest` takes the template's pin. The never-downgrade rule applies to `BACKLOG_MD_VERSION` the same way: a project value newer than the template's stays.
2. **Patch the Dockerfile in place (confirm first).** `.devcontainer/Dockerfile` is skipped by the U2 table (assembled), so it keeps `ARG CLAUDE_CODE_VERSION=latest` and the bare npm `RUN`. The pinned build arg already overrides that default, so the freeze is fixed by `devcontainer.json` alone; still offer to replace those two instructions with the Claude Code parts of the `Dockerfile.base` block (the default-less `ARG CLAUDE_CODE_VERSION`, the `LABEL dev.ralph.claude-code-version`, and the npm `RUN` with the `CLAUDE_CODE_VERSION` guard and the `claude --version` check) so a lost build arg fails the build instead of quietly installing `latest`. Remove the old `ARG` from wherever it sits (usually the top of the final stage) and place the default-less `ARG CLAUDE_CODE_VERSION` immediately before the `LABEL dev.ralph.claude-code-version` line, directly above the guarded npm `RUN`, with no `RUN` between them — a changed `ARG` value misses the cache for every `RUN` after its declaration, so an early `ARG` would rebuild the whole image on every bump. This patch leaves backlog.md alone: keep the project's `backlog.md` argument on the npm line as it is, and write no `ARG BACKLOG_MD_VERSION`, no `LABEL dev.ralph.backlog-md-version`, no `BACKLOG_MD_VERSION` guard and no `backlog --version` check. A `${BACKLOG_MD_VERSION}` reference without its `ARG` in the stage gets an empty value and fails the build. The "Unpinned backlog.md on upgrade" offer below pins backlog.md on the result. Show the diff, apply only on a yes, and label the file `skipped (assembled; version pin patched)` in U5 when it fires.

Whenever the pin changed, add to the U5 summary:

```
CLAUDE_CODE_VERSION is now pinned to <X.Y.Z> — the image needs a rebuild to pick
it up. --remove-existing-container / "Rebuild Container" recreates the container
but does NOT refresh cached image layers; the changed pin invalidates the npm
layer on the next build, and `devcontainer build --workspace-folder . --no-cache`
forces a fresh image. Check what a built image carries with:
  docker image inspect --format '{{ index .Config.Labels "dev.ralph.claude-code-version" }}' <image>
```

**Early Claude Code ARG on upgrade:** projects bootstrapped before TASK-272 declare `ARG CLAUDE_CODE_VERSION` (default-less) at the top of the final stage. A changed `ARG` value misses the cache for every `RUN` after its declaration, referenced or not, so each Claude Code bump rebuilds the whole image — about an hour for a large docs image — instead of only the npm step and the steps after it. When U2's status for the Dockerfile includes `early claude-code arg`, offer the in-place patch — confirm-only, the same shape as the uv pin patch below:

1. **If the version-pin patch above was accepted in this run**, it already placed the `ARG` right before the `LABEL`: re-run `early-claude-arg.sh check .devcontainer/Dockerfile` on the result, and when it exits 0 make no separate offer and add no `claude arg` label. Otherwise continue.
2. Run `bash ${CLAUDE_PLUGIN_ROOT}/skills/ralph-init/scripts/early-claude-arg.sh patch .devcontainer/Dockerfile > .devcontainer/Dockerfile.patched`. The script only prints; it never writes the Dockerfile. It moves the `ARG` line, with the `# No default on purpose …` comment lines directly above it, to just before `LABEL dev.ralph.claude-code-version` (before the npm `RUN` when there is no such `LABEL`); every other line is kept. The patch also refreshes the Claude block comment when it is the old text: if the comment lines between `# ---- Claude ----` and the moved `ARG` are exactly the two pre-TASK-272 paragraphs (the npm-step one, then the moved `# No default on purpose …` one), it prints the comment block of the shipped `Dockerfile.base` in their place. Any other comment there, such as a project's own note, is kept unchanged and the `ARG` still moves.
3. **Any exit other than 0** — 3 (the `ARG` has a default, is declared more than once in the final stage, the npm `RUN` is missing, or a `RUN` sits between the `LABEL` and the npm `RUN`), 2 (including an unreadable shipped `Dockerfile.base` when the old comment needs refreshing), or anything else: delete `.devcontainer/Dockerfile.patched`, show the script's stderr and the `check` output, tell the user to move the `ARG` by hand, and label the outcome `early claude-code arg, patch by hand` in U5. An `ARG CLAUDE_CODE_VERSION=latest` is the version-pin patch's job: when the user declined that patch, this one exits 3 too.
4. **Exit 0:** show `diff -u .devcontainer/Dockerfile .devcontainer/Dockerfile.patched` and ask:

   ```
   .devcontainer/Dockerfile declares CLAUDE_CODE_VERSION above other RUN steps, so every
   Claude Code bump rebuilds the whole image. Move the ARG next to the npm step? [y/N]
   ```

5. On **y**: `mv .devcontainer/Dockerfile.patched .devcontainer/Dockerfile` and label the outcome `claude arg moved` in U5. On **N** (default) or an empty answer: delete `.devcontainer/Dockerfile.patched`, leave the Dockerfile untouched, and label the outcome `early claude-code arg, user declined`. The next upgrade run offers the patch again, because U2 re-derives `early claude-code arg` from the Dockerfile.

**uv version pin on upgrade (here the Dockerfile patch is NOT optional):** the template's `devcontainer.json` also pins `UV_VERSION` (see the Init "uv version pin" note), and the never-downgrade rule above applies to its value too. What differs from `CLAUDE_CODE_VERSION` is the consequence of leaving the Dockerfile alone.

`COPY --from` cannot expand a build arg, so the pin only works through a named stage: a global `ARG UV_VERSION` before the first `FROM`, then `FROM ghcr.io/astral-sh/uv:${UV_VERSION} AS uv-bin`. A project bootstrapped before the pin has neither — its `.devcontainer/Dockerfile` still says `COPY --from=ghcr.io/astral-sh/uv:latest /uv /usr/local/bin/uv`. U4 rewrites `devcontainer.json`, so the project **gains** `"UV_VERSION"`, but Docker has nothing to apply it to: it reports the arg as unused, uv stays frozen on `latest` in the layer cache, and no `dev.ralph.uv-version` label appears. The project then *looks* pinned to a `grep` while nothing has changed. With `CLAUDE_CODE_VERSION` a pre-existing `ARG …=latest` absorbs the build arg, so that Dockerfile patch is hardening; **for uv there is no fallback at all, so the patch is required for the pin to have any effect.**

So the offer is driven by the Dockerfile's own state, not by U4 having rewritten `devcontainer.json`: whenever U2's status for `.devcontainer/Dockerfile` includes `floating uv copy`, offer the in-place patch. Keying it to the `devcontainer.json` rewrite would fire it once only — a user who declines has a current `devcontainer.json` on the next run, U4 no longer touches it, and the project would be reported up to date while still unpinned. First confirm `devcontainer.json` carries `"UV_VERSION"` after this run's writes (`grep '"UV_VERSION"' .devcontainer/devcontainer.json`); if it does not — the user skipped that file — do not offer, since the default-less `ARG` would fail every build, and label the Dockerfile `skipped (assembled; floating uv copy, needs devcontainer.json)` instead. Otherwise offer it — confirm-only, the same shape as the version-pin patch above:

1. Build the patched text without writing it: add a global `ARG UV_VERSION` and the `FROM ghcr.io/astral-sh/uv:${UV_VERSION} AS uv-bin` stage above the project's first `FROM`, and replace the floating `COPY --from=ghcr.io/astral-sh/uv:…` line with the `Dockerfile.base` block — the in-stage `ARG UV_VERSION`, `LABEL dev.ralph.uv-version`, `COPY --from=uv-bin /uv /usr/local/bin/uv`, and the guarded `RUN` that rejects a non-`X.Y.Z` value and checks `uv --version` against the pin.
2. Show `diff -u` of the current and patched files and ask:

   ```
   .devcontainer/Dockerfile still copies uv from a floating tag, so the UV_VERSION pin
   in devcontainer.json has no effect. Patch the Dockerfile to use it? [y/N]
   ```

3. **On a yes:** write it and label the file `skipped (assembled; uv pin patched)` in U5. **On N:** leave it, label the file `skipped (assembled; floating uv copy, user declined)`, and say plainly in the U5 summary that `UV_VERSION` is inert until the Dockerfile is patched, so the project is not pinned despite the value being present. Do not let the summary imply otherwise. The next upgrade run offers the patch again, because U2 re-derives `floating uv copy` from the Dockerfile.

A Dockerfile that already carries the pinned `uv-bin` stage — or that deliberately copies from a digest or a literal `X.Y.Z` tag — passes `floating-uv-copy.sh check`, keeps the plain `skipped (assembled)`, and gets no offer.

When both this and the Claude Code patch fire, join the outcomes in one label, version pin first — e.g. `skipped (assembled; version pin patched; uv pin patched)`. A project that predates TASK-242 can fire all three (Claude Code pin, uv pin, stale runtime copy) and the early-`ARG` and sudoers patches too; the `; `-joined pattern extends the same way, in the order version pin, claude arg, uv pin, runtime copy, sudoers, node base, backlog — e.g. `skipped (assembled; version pin patched; uv pin patched; runtime copy patched)` or `skipped (assembled; version pin patched; floating uv copy, user declined; stale runtime copy, user declined)`.

**Stale language-runtime copy on upgrade:** projects bootstrapped as Python or Documentation / Mixed before TASK-242 still carry `FROM python:3.14 AS python-runtime` and `COPY --from=python-runtime /usr/local /usr/local` in `.devcontainer/Dockerfile`. `python:3.14` is built on a newer Debian than the bookworm base (those projects still say `node:20`; the current template says `node:24-bookworm`), so that copy puts an interpreter linked against a glibc the image lacks first in `PATH`, and `python3 -c ''` cannot start. The upgraded pre-commit hook already skips a `python3` that cannot run, so commits still work; the image is degraded, not broken. When U2's status for the Dockerfile includes `stale runtime copy`, offer the in-place patch — confirm-only, the same shape as the version-pin patches above:

1. Run `bash ${CLAUDE_PLUGIN_ROOT}/skills/ralph-init/scripts/stale-runtime-copy.sh patch .devcontainer/Dockerfile > .devcontainer/Dockerfile.patched`. The script only prints; it never writes the Dockerfile. It replaces the stale stage (the `FROM … AS <stage>` line and the `###` banner above it) with the current `templates/devcontainer/lang/Dockerfile.lang.<flavour>`, and the paragraph holding the `COPY` with the first paragraph of the current `Dockerfile.install.<flavour>`; every other line is kept. The flavour comes from the file itself — `docs` when it carries `# ---- Documentation Tools ----`, `python` when the stage image is `python:*` — so a Mixed project gets the fragments it was assembled from.
2. **Any exit other than 0** — 3 (more than one stale copy, a stage no current fragment replaces, or a copy paragraph that also holds other instructions), 2 (a fragment could not be read), or anything else: delete `.devcontainer/Dockerfile.patched`, show the script's stderr and the `check` output, tell the user to fix the file by hand, and label it `skipped (assembled; stale runtime copy, patch by hand)` in U5.
3. **Exit 0:** show `diff -u .devcontainer/Dockerfile .devcontainer/Dockerfile.patched` and ask:

   ```
   .devcontainer/Dockerfile still copies a foreign python over /usr/local, so python3 in the
   image cannot start. Replace the stale stage and copy with the current language fragment? [y/N]
   ```

4. On **y**: `mv .devcontainer/Dockerfile.patched .devcontainer/Dockerfile` and label the file `skipped (assembled; runtime copy patched)` in U5. On **N** (default) or an empty answer: delete `.devcontainer/Dockerfile.patched`, leave the Dockerfile untouched, and label it `skipped (assembled; stale runtime copy, user declined)`. Never write the Dockerfile without the explicit yes.

A project that deliberately re-pinned the stage and the base to the **same** Debian suite (for example `python:3.14-bookworm` over `node:24-bookworm`) passes `check`, so none of this fires for it. When the patch was applied, add to the U5 summary that the image needs a rebuild to drop the copied interpreter. When either version-pin patch also fired, join the outcomes in one label, version pin first — e.g. `skipped (assembled; version pin patched; runtime copy patched)` or `skipped (assembled; version pin patched; stale runtime copy, user declined)`.

**Broad sudoers chown on upgrade:** projects bootstrapped before TASK-271 grant `node` `/bin/chown` with any arguments in `/etc/sudoers.d/node-firewall`. With it, `node` can take ownership of the root-owned `/usr/local/bin/init-firewall.sh`, which it may run as root, rewrite it, and so get root and drop the firewall — the only isolation for `claude --dangerously-skip-permissions`. The current `Dockerfile.base` grants only `/bin/chown node\:node /workspace/.venv`, the exact command `postCreateCommand` runs, and checks the file with `visudo -cf`. When U2's status for the Dockerfile includes `broad sudoers chown`, offer the in-place patch — confirm-only, the same shape as the uv pin patch:

1. Run `bash ${CLAUDE_PLUGIN_ROOT}/skills/ralph-init/scripts/broad-sudoers-chown.sh patch .devcontainer/Dockerfile .devcontainer/devcontainer.json > .devcontainer/Dockerfile.patched` — after U4's `devcontainer.json` write, so it reads the `postCreateCommand` the container will actually run. The script only prints; it never writes the Dockerfile. It replaces the grant with the `Dockerfile.base` one and ends the `RUN` with `&& visudo -cf /etc/sudoers.d/node-firewall` when it does not already; every other line is kept.
2. **Any exit other than 0** — 3 (the grant lists a command other than `init-firewall.sh` and the bare `/bin/chown`, there is more than one broad grant, the `echo` spans several lines, `postCreateCommand` is not a one-line string, or it runs a `sudo` command other than `sudo chown node:node /workspace/.venv`, which the narrowed grant would refuse), 2, or anything else: delete `.devcontainer/Dockerfile.patched`, show the script's stderr and the `check` output, tell the user to narrow the grant by hand, and label the outcome `broad sudoers chown, patch by hand` in U5.
3. **Exit 0:** show `diff -u .devcontainer/Dockerfile .devcontainer/Dockerfile.patched` and ask:

   ```
   .devcontainer/Dockerfile lets node run /bin/chown with any arguments as root, which is
   enough to take over the firewall script. Narrow the grant to the .venv chown? [y/N]
   ```

4. On **y**: `mv .devcontainer/Dockerfile.patched .devcontainer/Dockerfile` and label the outcome `sudoers narrowed` in U5. On **N** (default) or an empty answer: delete `.devcontainer/Dockerfile.patched`, leave the Dockerfile untouched, and label the outcome `broad sudoers chown, user declined`. The next upgrade run offers the patch again, because U2 re-derives `broad sudoers chown` from the Dockerfile.

Run this offer after the others above, so its `diff -u` shows only the sudoers change.

**Outdated Node base on upgrade:** projects bootstrapped before TASK-347 build the devcontainer stage `FROM node:20`, while the pinned Claude Code declares `engines.node >=22.0.0` — the npm step warns `EBADENGINE`, the CLI runs on an unsupported Node, and Node 20 gets no security fixes. When U2's status for the Dockerfile includes `outdated node base`, offer the in-place patch — confirm-only, the same shape as the patches above, and last among them, so its `diff -u` shows only the `FROM` change:

1. Run `bash ${CLAUDE_PLUGIN_ROOT}/skills/ralph-init/scripts/outdated-node-base.sh patch .devcontainer/Dockerfile > .devcontainer/Dockerfile.patched`. The script only prints; it never writes the Dockerfile. It replaces the image on the last `FROM` with the shipped `Dockerfile.base` one (`node:24-bookworm`), keeping flags such as `--platform` and an `AS <name>` suffix; every other line is kept.
2. **Any exit other than 0** — 3 (the tag carries a suffix other than the shipped suite, such as `node:20-bullseye`, `node:20-slim` or `node:20-alpine`: moving it would change the Debian suite or the variant under the project's own packages and copies), 2, or anything else: delete `.devcontainer/Dockerfile.patched`, show the script's stderr and the `check` output, and tell the user to fix it by hand: change that `FROM` to `node:24-bookworm` (or another tag of Node 24 or newer, the shipped major, that names the suite the project's copied stages pin — a Node 22 or 23 tag clears `EBADENGINE` but U2 keeps reporting `outdated node base`), then confirm `stale-runtime-copy.sh check .devcontainer/Dockerfile` still exits 0. Label the outcome `outdated node base, patch by hand` in U5.
3. **Exit 0:** first run `stale-runtime-copy.sh check .devcontainer/Dockerfile.patched`; when it exits non-zero while the same check on `.devcontainer/Dockerfile` exits 0, the move would break a deliberate suite pin — treat it as exit 3 above. Otherwise show `diff -u .devcontainer/Dockerfile .devcontainer/Dockerfile.patched` and ask:

   ```
   .devcontainer/Dockerfile builds on an older Node than the shipped node:24-bookworm base
   (below Node 22, npm also warns EBADENGINE). Move the base to node:24-bookworm? [y/N]
   ```

4. On **y**: `mv .devcontainer/Dockerfile.patched .devcontainer/Dockerfile` and label the outcome `node base moved` in U5. On **N** (default) or an empty answer: delete `.devcontainer/Dockerfile.patched`, leave the Dockerfile untouched, and label the outcome `outdated node base, user declined`. The next upgrade run offers the patch again, because U2 re-derives `outdated node base` from the Dockerfile.

**Unpinned backlog.md on upgrade:** projects bootstrapped before TASK-349 install a bare `backlog.md` in the npm step, so the version moves to whatever npm has the next time that step re-runs. When U2's status for the Dockerfile includes `unpinned backlog`, offer the in-place patch — confirm-only, the same shape as the patches above, and last among them, so its `diff -u` shows only the backlog.md change:

1. Run it after the version-pin patch above, on its result when that patch was accepted in this run. That patch never pins backlog.md, so this offer is the only place the backlog.md pin is written on upgrade. Confirm `devcontainer.json` carries `"BACKLOG_MD_VERSION"` after this run's writes (`grep '"BACKLOG_MD_VERSION"' .devcontainer/devcontainer.json`); if it does not — the user skipped that file — do not offer, since the default-less `ARG` would fail every build, and label the outcome `unpinned backlog, needs devcontainer.json` in U5.
2. Run `bash ${CLAUDE_PLUGIN_ROOT}/skills/ralph-init/scripts/unpinned-backlog.sh patch .devcontainer/Dockerfile > .devcontainer/Dockerfile.patched`. The script only prints; it never writes the Dockerfile. It adds `ARG BACKLOG_MD_VERSION` and `LABEL dev.ralph.backlog-md-version` (after `ARG CLAUDE_CODE_VERSION` and `LABEL dev.ralph.claude-code-version` when those two directly precede the npm `RUN`, else directly above it), the guard that refuses a value that is not `X.Y.Z` ahead of the npm line, `backlog.md@${BACKLOG_MD_VERSION}` in place of the bare `backlog.md`, and `&& backlog --version | grep -qxF "${BACKLOG_MD_VERSION}"` at the end of the `RUN`; every other line is kept.
3. **Any exit other than 0** — 3 (backlog.md carries a tag such as `@latest`, it is installed more than once in the final stage, an `ARG BACKLOG_MD_VERSION` already exists there, or the npm line neither starts the `RUN` nor continues it with `&&`), 2, or anything else: delete `.devcontainer/Dockerfile.patched`, show the script's stderr and the `check` output, tell the user to pin it by hand the way `Dockerfile.base` does, and label the outcome `unpinned backlog, patch by hand` in U5.
4. **Exit 0:** show `diff -u .devcontainer/Dockerfile .devcontainer/Dockerfile.patched` and ask:

   ```
   .devcontainer/Dockerfile installs backlog.md with no version, so the next rebuild of the
   npm step takes whatever npm has. Pin it to BACKLOG_MD_VERSION from devcontainer.json? [y/N]
   ```

5. On **y**: `mv .devcontainer/Dockerfile.patched .devcontainer/Dockerfile` and label the outcome `backlog pinned` in U5. On **N** (default) or an empty answer: delete `.devcontainer/Dockerfile.patched`, leave the Dockerfile untouched, and label the outcome `unpinned backlog, user declined`. The next upgrade run offers the patch again, because U2 re-derives `unpinned backlog` from the Dockerfile.

All seven Dockerfile outcomes join in one label in the order version pin, claude arg, uv pin, runtime copy, sudoers, node base, backlog — e.g. `skipped (assembled; version pin patched; claude arg moved; uv pin patched; runtime copy patched; sudoers narrowed; node base moved; backlog pinned)` or `skipped (assembled; early claude-code arg, user declined; broad sudoers chown, patch by hand; outdated node base, user declined; unpinned backlog, user declined)`.

**If the project already applied the `devcontainer.json` fix above by hand**, U4's overwrite is still the right outcome — the template is the canonical shape — but say so explicitly in the U5 summary rather than letting the rewrite look like a surprise, and check that `.devcontainer/container-settings.local.json` survived with the sandbox switch intact.

In the same case — and only then, since a project without `.devcontainer/` never gets the mountpoint — append `.venv/` to `.gitignore` if absent: the overlay creates an empty `.venv/` directory in the project root even for non-Python projects. `.gitignore` is skipped by the U2 status table (append-only, never diffed), so this step is the one place the entry gets added on upgrade; when it fires, label the file `skipped (append-only; .venv/ appended)` in the U5 summary instead of the plain `skipped (append-only)`.

**Obsidian folder on upgrade:** projects bootstrapped before TASK-358 track `.obsidian/app.json`, `.obsidian/hotkeys.json` and `.obsidian/snippets/wide-tables.css`, and ignore only some other files of the folder. Obsidian rewrites `app.json` whenever a setting changes, so opening the vault leaves uncommitted changes. When U2 added the `.obsidian/ (local settings)` row, with or without `.devcontainer/`:

1. Run `bash ${CLAUDE_PLUGIN_ROOT}/skills/ralph-init/scripts/docs-project.sh apply .`. It appends `.obsidian/` to `.gitignore` when no line ignores the whole folder yet, and adds `docs_rules=on` to `.claude/task-reviewer.conf` when the file has no `docs_rules` line; an explicit `docs_rules=off` stays. When git ignores that file, it also appends `!.claude/task-reviewer.conf` to `.gitignore`. Old lines for single `.obsidian/` files stay, they are harmless. A second run changes neither file. Relay its output. A `WARN` means git still ignores `.claude/task-reviewer.conf` because of another line (a plain `.claude/`, or `.claude/*` below the re-include line): tell the user to fix `.gitignore` by hand; U2 reports the row until then. When it appended anything to `.gitignore`, label that file `skipped (append-only; obsidian lines appended)` in the U5 summary; when the `.venv/` step above fired too, join them: `skipped (append-only; .venv/ appended; obsidian lines appended)`.
2. Run `git ls-files .obsidian`. No output means nothing is tracked: label the row `updated` in U5 and stop here. Otherwise an ignore line has no effect on these files until they are untracked. Show the list, and the local task branches from `git branch --list 'task-*'`.
3. **Warn before asking.** Untracking keeps the files on disk now, but git can still overwrite or delete them later:
   - **This clone, this upgrade.** `master` tracks the files until the upgrade branch is merged. Checking out `master` overwrites the local files with its version, and the merge then deletes them.
   - **Other task branches.** A branch that still tracks the files does the same after the merge: checking it out overwrites the local files with its version, and going back to `master` deletes them. Recommend doing this step with no other task branch open.
   - **Every other clone.** Pulling the commit that untracks the files deletes them there. When one of them has local changes, the pull stops instead: back the folder up, discard those changes with `git checkout HEAD -- .obsidian`, then pull.

   Say to copy `.obsidian/` somewhere outside the repository first, here and in every other clone before it pulls, and to copy it back after the merge or pull.
4. Ask:

   ```
   git tracks <n> file(s) under .obsidian/. Stop tracking them (git rm -r --cached .obsidian)?
   They stay on disk now; back up .obsidian/ first, see the warning above. [y/N]
   ```

5. On **y**: run `git rm -r --cached .obsidian` and label the row `updated (untracked; back up .obsidian/ before merging or pulling)` in U5. The removal is committed on the upgrade branch with the rest of U4. If the command fails, relay its message, never add `-f`, and label the row `failed`. On **N** (default) or an empty answer: leave the index alone and label the row `skipped (tracked, user declined)`. The next upgrade makes the offer again, because U2 re-derives the row from `git ls-files`.

---

### U4.5: Offer `.mcp.json` host-rewrite (per-consumer, confirm-only)

`.mcp.json` is **per-consumer and not Ralph-owned**, so it is deliberately absent from the U2 status table and the U4 sync — upgrade must **never silently rewrite it**. This step only *offers* a targeted host-rewrite so an existing `.mcp.json` can use the `MCP_GATEWAY_HOST` slot the updated `devcontainer.json` now provides (see the Init "Host MCP gateway slot" note for the convention).

**This step is silent when it does not apply** — print nothing and proceed to U5 when `.mcp.json` is absent, contains no http-type MCP server, or every http server already uses `${MCP_GATEWAY_HOST...}`.

1. If `.mcp.json` does not exist in the project root, skip silently to U5.
2. Read `.mcp.json`. For each server under `mcpServers` whose `type` is `http` (or that carries a `url`), inspect the URL host.
3. Collect only servers whose URL host is exactly `localhost` or `127.0.0.1`. Ignore any URL that already contains `${MCP_GATEWAY_HOST`, a non-loopback host, or a non-http server. If none remain, skip silently to U5.
4. For each collected server, compute the rewrite that substitutes **only the host** with `${MCP_GATEWAY_HOST:-localhost}` — scheme, port, path, headers, and everything else unchanged:
   - `http://localhost:<port>/<path>` → `http://${MCP_GATEWAY_HOST:-localhost}:<port>/<path>`
   - `http://127.0.0.1:<port>/<path>` → `http://${MCP_GATEWAY_HOST:-localhost}:<port>/<path>`
5. Present a **before/after unified diff** of the proposed change and ask:

   ```
   Rewrite <n> .mcp.json server url(s) to ${MCP_GATEWAY_HOST:-localhost} so they resolve to the
   host gateway inside the devcontainer (and stay localhost on the host)? This edits your
   (non-Ralph) .mcp.json. [y/N]
   ```

6. On **y**: apply the host substring rewrite only (do not reformat or re-key the rest of the file) and print `  .mcp.json rewritten (<n> url(s))`. On **N** (default) or an empty answer: leave the file untouched and print `  .mcp.json skipped (user)`.

Never rewrite silently and never touch anything but the loopback host substring. When in doubt, leave the entry and let the user decide.

---

### U5: Summary

Print which files were updated and their final status:

```
Ralph upgrade complete!

  ralph.sh                          updated
  refine.sh                         updated
  CLAUDE.md (generic section)       current
  plugin hooks                      migrated (tracked + clone; commit the tracked part once)
  .git/hooks/post-commit            updated (plugin shim)
  .git/hooks/commit-msg             updated (plugin shim)
  .git/hooks/pre-commit             updated (plugin shim)
  .claude/settings.json             skipped (no template; legacy guard entries removed)
  .claude/hooks/                    updated (legacy copies removed)
  .claude/settings.local.json       updated
  .claude/brainstorm-rules.md       updated
  .devcontainer/devcontainer.json   skipped (no .devcontainer/)
  .devcontainer/init-firewall.sh    skipped (no .devcontainer/)
  .devcontainer/Dockerfile          skipped (assembled)
  .gitignore                        skipped (append-only)
```

Use these labels:
- **updated** — file was overwritten with the latest template, or replaced by the plugin-hooks migration
- **migrated** — `plugin hooks` only: both parts of the migration ran; add "a second clone runs only `migrate-plugin-hooks.sh clone` after `git pull`"
- **created** — file was missing and has been created
- **current** — file already matched the template
- **skipped (reason)** — file was excluded from checks, with reason in parentheses
- **skipped (user)** — user chose to skip this file
- **`CLAUDE.md (headings sentence)`** — print this row only when U2 added it: **updated**, **skipped (user)** or **failed**, the outcome of the U4 "Headings sentence on upgrade" offer
- **skipped (append-only; .venv/ appended)** / **skipped (append-only; obsidian lines appended)** — `.gitignore` only: the U4 `.venv/` step or the U4 "Obsidian folder on upgrade" step appended a missing line; when both fire, join them as `skipped (append-only; .venv/ appended; obsidian lines appended)`.
- **`.obsidian/ (local settings)`** — print this row only when U2 added it: **updated**, **updated (untracked; back up .obsidian/ before merging or pulling)**, **skipped (tracked, user declined)**, **skipped (user)** or **failed**, the outcome of the U4 "Obsidian folder on upgrade" step. When it changed `.claude/task-reviewer.conf`, name the added `docs_rules=on` too.
- **skipped (assembled; runtime copy patched)** / **skipped (assembled; stale runtime copy, user declined)** / **skipped (assembled; stale runtime copy, patch by hand)** — `.devcontainer/Dockerfile` only: the outcome of the U4 "Stale language-runtime copy on upgrade" offer. A declined or by-hand result means `python3` in the image still cannot start.
- **skipped (assembled; uv pin patched)** / **skipped (assembled; floating uv copy, user declined)** / **skipped (assembled; floating uv copy, needs devcontainer.json)** — `.devcontainer/Dockerfile` only: the outcome of the U4 "uv version pin on upgrade" offer. The last two mean uv is still unpinned; the next upgrade run offers the patch again.
- **skipped (assembled; claude arg moved)** / **skipped (assembled; early claude-code arg, user declined)** / **skipped (assembled; early claude-code arg, patch by hand)** — `.devcontainer/Dockerfile` only: the outcome of the U4 "Early Claude Code ARG on upgrade" offer. The last two mean every Claude Code bump still rebuilds the whole image.
- **skipped (assembled; sudoers narrowed)** / **skipped (assembled; broad sudoers chown, user declined)** / **skipped (assembled; broad sudoers chown, patch by hand)** — `.devcontainer/Dockerfile` only: the outcome of the U4 "Broad sudoers chown on upgrade" offer. The last two mean `node` can still get root inside the container.
- **skipped (assembled; node base moved)** / **skipped (assembled; outdated node base, user declined)** / **skipped (assembled; outdated node base, patch by hand)** — `.devcontainer/Dockerfile` only: the outcome of the U4 "Outdated Node base on upgrade" offer. The last two leave the image on an older Node than the template; below Node 22, Claude Code also runs on a Node it does not support.
- **skipped (assembled; backlog pinned)** / **skipped (assembled; unpinned backlog, user declined)** / **skipped (assembled; unpinned backlog, patch by hand)** / **skipped (assembled; unpinned backlog, needs devcontainer.json)** — `.devcontainer/Dockerfile` only: the outcome of the U4 "Unpinned backlog.md on upgrade" offer. The last three mean the next rebuild of the npm step still installs whatever backlog.md npm has.

When several Dockerfile outcomes apply, join them in one label with `; `, in the order version pin, claude arg, uv pin, runtime copy, sudoers, node base, backlog — e.g. `skipped (assembled; version pin patched; claude arg moved; uv pin patched; runtime copy patched; sudoers narrowed; node base moved; backlog pinned)`. U2 re-derives every status from the Dockerfile on each run, so a declined or by-hand patch is offered again next time.

When the early-`ARG`, the sudoers, the Node base or the backlog.md patch was written, add to the summary:

```
.devcontainer/Dockerfile changed — the image needs a rebuild to pick it up:
/ralph-run rebuild=true, or "Dev Containers: Rebuild Container".
```

When the `ARG` moved, add that this first rebuild redoes every step once — every `RUN` that followed the old `ARG` now has a different cache key — and that later Claude Code bumps rebuild only the npm step and the steps after it.
