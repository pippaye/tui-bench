ARG BASE_IMAGE_NAME=swe-tui-bench/base
ARG BASE_IMAGE_TAG=latest

FROM ${BASE_IMAGE_NAME}:${BASE_IMAGE_TAG}

ENV PIP_CACHE_DIR=${SWE_TUI_CACHE_HOME}/python/pip
ENV UV_CACHE_DIR=${SWE_TUI_CACHE_HOME}/python/uv

RUN curl -LsSf https://astral.sh/uv/install.sh | sh
RUN mkdir -p ${PIP_CACHE_DIR} ${UV_CACHE_DIR}
