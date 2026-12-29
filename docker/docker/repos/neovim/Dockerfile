ARG lang=c
ARG BASE_IMAGE_NAME=swe-tui-bench/per-lang/${lang}
ARG BASE_IMAGE_TAG=latest

FROM ${BASE_IMAGE_NAME}:${BASE_IMAGE_TAG}
RUN git clone https://github.com/neovim/neovim.git /testbed


RUN apt-get update \
  && apt-get install -y --no-install-recommends \
  gettext \
  && rm -rf /var/lib/apt/lists/*

COPY test.sh ${SWE_TUI_BIN}/
COPY reporter.lua /
