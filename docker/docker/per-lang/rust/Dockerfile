ARG BASE_IMAGE_NAME=swe-tui-bench/base
ARG BASE_IMAGE_TAG=latest

FROM ${BASE_IMAGE_NAME}:${BASE_IMAGE_TAG}

RUN curl --proto '=https' --tlsv1.2 -sSf https://sh.rustup.rs | sh -s -- -y
RUN apt-get update \
  && apt-get install -y --no-install-recommends \
  openssl \
  libssl-dev \
  libcap-dev \
  && rm -rf /var/lib/apt/lists/*

ENV CARGO_HOME=${SWE_TUI_CACHE_HOME}/cargo
ENV RUSTUP_HOME=${SWE_TUI_CACHE_HOME}/rustup
ENV CARGO_TARGET_DIR=${SWE_TUI_CACHE_HOME}/cargo-target

RUN mkdir -p ${CARGO_HOME} ${CARGO_TARGET_DIR} ${RUSTUP_HOME}

RUN . "/root/.cargo/env" \
  && rustup default stable \
  && rustup component add rustfmt \
  && rustup component add clippy \
  && cargo install --locked cargo-nextest
