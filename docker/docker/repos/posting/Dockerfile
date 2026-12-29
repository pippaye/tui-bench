ARG lang=python
ARG BASE_IMAGE_NAME=swe-tui-bench/per-lang/${lang}
ARG BASE_IMAGE_TAG=latest

FROM ${BASE_IMAGE_NAME}:${BASE_IMAGE_TAG}
RUN git clone https://github.com/darrenburns/posting.git /testbed

COPY test.sh ${SWE_TUI_BIN}/
