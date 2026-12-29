FROM ubuntu:24.04

ARG DEBIAN_FRONTEND=noninteractive

ENV SWE_TUI_HOME=/opt/swe-tui
ENV SWE_TUI_CACHE_HOME=${SWE_TUI_HOME}/cache
ENV SWE_TUI_BIN=${SWE_TUI_HOME}/bin
ENV SWE_TUI_ARTIFACTS_DIR=${SWE_TUI_HOME}/artifacts
ENV SWE_TUI_WORKSPACE_ROOT=/testbed

ENV LANG=C.UTF-8 \
  LC_ALL=C.UTF-8 \
  PAGER=cat \
  MANPAGER=cat \
  LESS=-R \
  TERM=xterm-256color \
  TQDM_DISABLE=1 \
  PATH="${SWE_TUI_BIN}:${PATH}"

RUN apt-get update \
  && apt-get install -y --no-install-recommends \
  build-essential \
  libc6-dev \
  pkg-config \
  bash \
  ca-certificates \
  curl \
  wget \
  git \
  git-lfs \
  openssh-client \
  patch \
  diffutils \
  coreutils \
  findutils \
  grep \
  sed \
  gawk \
  jq \
  ripgrep \
  tar \
  gzip \
  bzip2 \
  xz-utils \
  unzip \
  zip \
  file \
  procps \
  psmisc \
  time \
  tzdata \
  just \
  python3 \
  python3-venv \
  python3-pip \
  tmux \
  fd-find \
  zoxide \
  xmlstarlet \
  && git lfs install --system \
  && rm -rf /var/lib/apt/lists/* \
  && ln -s $(which fdfind) /bin/fd

RUN mkdir -p ${SWE_TUI_WORKSPACE_ROOT} \
  && git config --system --add safe.directory ${SWE_TUI_WORKSPACE_ROOT} \
  && git config --system advice.detachedHead false \
  && git config --system core.pager cat \
  && git config --system --add safe.directory ${SWE_TUI_WORKSPACE_ROOT} \
  && mkdir -p ${SWE_TUI_HOME} ${SWE_TUI_CACHE_HOME} ${SWE_TUI_ARTIFACTS_DIR} ${SWE_TUI_BIN} \
  && git config --global user.email "agent" \
  && git config --global user.name "agent"

WORKDIR ${SWE_TUI_WORKSPACE_ROOT}


CMD ["/bin/bash"]
