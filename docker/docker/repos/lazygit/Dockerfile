ARG lang=golang
ARG BASE_IMAGE_NAME=swe-tui-bench/per-lang/${lang}
ARG BASE_IMAGE_TAG=latest

FROM ${BASE_IMAGE_NAME}:${BASE_IMAGE_TAG}
RUN git clone https://github.com/jesseduffield/lazygit.git /testbed

COPY test.sh e2e.sh ${SWE_TUI_BIN}/
