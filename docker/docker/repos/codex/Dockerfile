# https://github.com/openai/codex/blob/main/docs/install.md
#

ARG lang=rust
ARG BASE_IMAGE_NAME=swe-tui-bench/per-lang/${lang}
ARG BASE_IMAGE_TAG=latest

FROM ${BASE_IMAGE_NAME}:${BASE_IMAGE_TAG}
RUN git clone https://github.com/openai/codex.git /testbed

ENV RUST_MIN_STACK=8388608

COPY test.sh ${SWE_TUI_BIN}/
