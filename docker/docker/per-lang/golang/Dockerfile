ARG BASE_IMAGE_NAME=swe-tui-bench/base
ARG BASE_IMAGE_TAG=latest

FROM ${BASE_IMAGE_NAME}:${BASE_IMAGE_TAG}


ARG GOLANG_URL=https://go.dev/dl/go1.26.3.linux-amd64.tar.gz

RUN curl -fsSL ${GOLANG_URL} | tar -C /usr/local -xz
ENV PATH="/root/go/bin:/usr/local/go/bin:${PATH}"
ENV GOMODCACHE=${SWE_TUI_CACHE_HOME}/go/pkg-mod
ENV GOCACHE=${SWE_TUI_CACHE_HOME}/go/build
RUN mkdir ${GOCACHE} ${GOMODCACHE} -p
RUN go install gotest.tools/gotestsum@latest
