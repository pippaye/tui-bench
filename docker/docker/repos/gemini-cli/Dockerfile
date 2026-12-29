ARG lang=node
ARG BASE_IMAGE_NAME=swe-tui-bench/per-lang/${lang}
ARG BASE_IMAGE_TAG=latest

FROM ${BASE_IMAGE_NAME}:${BASE_IMAGE_TAG}
RUN git clone https://github.com/google-gemini/gemini-cli.git /testbed

ENV GEMINI_CLI_TRUST_WORKSPACE=true
ENV GEMINI_API_KEY="sk-dummy"

COPY ./test.sh ${SWE_TUI_BIN}/
COPY ./e2e-junit.patch /
COPY ./hack-base-url.patch /
