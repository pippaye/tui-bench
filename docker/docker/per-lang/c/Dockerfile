ARG BASE_IMAGE_NAME=swe-tui-bench/base
ARG BASE_IMAGE_TAG=latest

FROM ${BASE_IMAGE_NAME}:${BASE_IMAGE_TAG}

RUN apt-get update \
  && apt-get install -y --no-install-recommends \
  ninja-build \
  ccache \
  cmake \
  && rm -rf /var/lib/apt/lists/*
RUN mkdir ${SWE_TUI_CACHE_HOME}/ccache
ENV CCACHE_DIR=${SWE_TUI_CACHE_HOME}/ccache
