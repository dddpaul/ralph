# No default on purpose: UV_VERSION comes from devcontainer.json build.args as a
# concrete X.Y.Z, for the same reason CLAUDE_CODE_VERSION does — a floating tag
# is resolved once and then frozen in the layer cache, so the image silently
# ages. It is declared here, before the first FROM, because `COPY --from` cannot
# expand a build arg ("variable expansion is not supported for --from"); uv
# therefore arrives through a named stage instead of a direct image reference.
# BuildKit warns InvalidDefaultArgInFrom here precisely because there is no
# default — that is the point: a lost build arg must fail, not float. Do not
# silence it by giving UV_VERSION a default.
ARG UV_VERSION

###
### Stage 0: uv binary
###
FROM ghcr.io/astral-sh/uv:${UV_VERSION} AS uv-bin

###
### Stage 1: Language Runtime
###
### Replace this stage with your project's language runtime (python:3.x, ruby:3.x, openjdk:21, etc.)
### Then update the COPY command in Stage 2 to copy the appropriate binaries/libraries
###
FROM golang:1.25 AS golang

###
### Stage 2: DevContainer
###
FROM node:20

ARG TZ
ENV TZ="$TZ"

# Install basic development tools and networking utilities
RUN apt-get update && apt-get install -y --no-install-recommends \
  less \
  git \
  procps \
  sudo \
  socat \
  fzf \
  zsh \
  man-db \
  unzip \
  gnupg2 \
  gh \
  iptables \
  ipset \
  iproute2 \
  dnsutils \
  aggregate \
  jq \
  nano \
  vim \
  wget \
  ca-certificates \
  && apt-get clean && rm -rf /var/lib/apt/lists/*

# ---- Language Runtime (from multi-stage) ----
# If using a different language, update this section. A stage copied into the
# image's own /usr/local must be built on the same Debian suite as the base
# above (node:20 = bookworm, glibc 2.36) — an interpreter from a newer suite
# lands first in PATH and cannot start (TASK-242). For Python there is nothing
# to copy: uv and Python 3.14 are installed below for every language.
# Ruby: COPY --from=ruby:3.3-bookworm /usr/local /usr/local
# Java: COPY --from=openjdk:21-bookworm /usr/local/openjdk-* /usr/local/jdk
COPY --from=golang /usr/local/go /usr/local/go
ENV PATH="/usr/local/go/bin:${PATH}"

# Ensure default node user has access to /usr/local/share
RUN mkdir -p /usr/local/share/npm-global \
 && chown -R node:node /usr/local/share

ARG USERNAME=node

# Persist bash history
RUN SNIPPET="export PROMPT_COMMAND='history -a' && export HISTFILE=/commandhistory/.bash_history" \
 && mkdir /commandhistory \
 && touch /commandhistory/.bash_history \
 && chown -R $USERNAME /commandhistory

# DevContainer marker
ENV DEVCONTAINER=true

# Workspace and Claude config
RUN mkdir -p /workspace /home/node/.claude \
 && chown -R node:node /workspace /home/node/.claude

WORKDIR /workspace

# Switch to non-root user
USER node

# NPM globals
ENV NPM_CONFIG_PREFIX=/usr/local/share/npm-global
ENV PATH=$PATH:/usr/local/share/npm-global/bin

# Shell & editor defaults
ENV SHELL=/bin/zsh
ENV EDITOR=nano
ENV VISUAL=nano

# ---- ZSH + powerline10k ----
ARG ZSH_IN_DOCKER_VERSION=1.2.0
RUN sh -c "$(wget -O- https://github.com/deluan/zsh-in-docker/releases/download/v${ZSH_IN_DOCKER_VERSION}/zsh-in-docker.sh)" -- \
  -p git \
  -p fzf \
  -a "source /usr/share/doc/fzf/examples/key-bindings.zsh" \
  -a "source /usr/share/doc/fzf/examples/completion.zsh" \
  -a "export PROMPT_COMMAND='history -a' && export HISTFILE=/commandhistory/.bash_history" \
  -x

# ---- Claude ----
# No default on purpose: the version comes from devcontainer.json build.args,
# a concrete X.Y.Z. A floating tag like `latest` is resolved once and then
# frozen in the layer cache, so the image silently ages; the RUN below refuses
# one. The ARG is declared here, not at the top of the stage: a changed ARG
# value invalidates the cache of every RUN after its declaration, whether or
# not the RUN references it. So bumping CLAUDE_CODE_VERSION re-runs this step
# and everything after it, and nothing before it; keep RUNs out of the gap
# between this ARG and the npm RUN. The label lets `docker image inspect`
# report the version.
ARG CLAUDE_CODE_VERSION
ARG BACKLOG_MD_VERSION
LABEL dev.ralph.claude-code-version="${CLAUDE_CODE_VERSION}"
LABEL dev.ralph.backlog-md-version="${BACKLOG_MD_VERSION}"
RUN { echo "${CLAUDE_CODE_VERSION}" | grep -Eqx '[0-9]+\.[0-9]+\.[0-9]+' \
    || { echo "CLAUDE_CODE_VERSION must be a concrete X.Y.Z, got '${CLAUDE_CODE_VERSION}'" >&2; exit 1; }; } \
  && { echo "${BACKLOG_MD_VERSION}" | grep -Eqx '[0-9]+\.[0-9]+\.[0-9]+' \
    || { echo "BACKLOG_MD_VERSION must be a concrete X.Y.Z, got '${BACKLOG_MD_VERSION}'" >&2; exit 1; }; } \
  && npm install -g @anthropic-ai/claude-code@${CLAUDE_CODE_VERSION} backlog.md@${BACKLOG_MD_VERSION} \
  && claude --version | grep -qF "${CLAUDE_CODE_VERSION}" \
  && backlog --version | grep -qxF "${BACKLOG_MD_VERSION}"

# ---- uv + Python 3.14 (required by Ralph orchestrator regardless of project language) ----
# Bumping UV_VERSION changes this layer's cache key, so the next build recopies
# the binary; the label lets `docker image inspect` report the version without
# starting a container. uv runs the orchestrator, installs the interpreter and
# executes every PEP 723 script, so a silently stale one is a confusing
# resolver error rather than an obvious "your uv is old".
ARG UV_VERSION
LABEL dev.ralph.uv-version="${UV_VERSION}"
USER root
COPY --from=uv-bin /uv /usr/local/bin/uv
USER node
RUN { echo "${UV_VERSION}" | grep -Eqx '[0-9]+\.[0-9]+\.[0-9]+' \
    || { echo "UV_VERSION must be a concrete X.Y.Z, got '${UV_VERSION}'" >&2; exit 1; }; } \
  && uv --version | grep -qF "${UV_VERSION}" \
  && uv python install 3.14

# ---- Firewall script ----
COPY init-firewall.sh /usr/local/bin/
USER root
RUN chmod +x /usr/local/bin/init-firewall.sh \
 && echo "node ALL=(root) NOPASSWD: /usr/local/bin/init-firewall.sh, /bin/chown node\:node /workspace/.venv" > /etc/sudoers.d/node-firewall \
 && chmod 0440 /etc/sudoers.d/node-firewall \
 && visudo -cf /etc/sudoers.d/node-firewall

USER node
