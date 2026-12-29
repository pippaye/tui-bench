ARG lang=rust
ARG BASE_IMAGE_NAME=swe-tui-bench/per-lang/${lang}
ARG BASE_IMAGE_TAG=latest

FROM ${BASE_IMAGE_NAME}:${BASE_IMAGE_TAG}

RUN git clone https://github.com/zellij-org/zellij.git /testbed

RUN ln -s "$CARGO_TARGET_DIR" /testbed/target

ARG PROTOC_URL=https://github.com/protocolbuffers/protobuf/releases/download/v35.0/protoc-35.0-linux-x86_64.zip

RUN curl -fsSL -o /tmp/protoc.zip ${PROTOC_URL} \
  && unzip -j /tmp/protoc.zip bin/protoc -d /bin \
  && rm /tmp/protoc.zip \
  && chmod +x /bin/protoc

COPY ./test.sh ${SWE_TUI_BIN}/
