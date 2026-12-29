ARG BASE_IMAGE_NAME=swe-tui-bench/per-lang/rust
ARG BASE_IMAGE_TAG=latest

FROM ${BASE_IMAGE_NAME}:${BASE_IMAGE_TAG}


RUN curl -fsSL https://deb.nodesource.com/setup_20.x | bash -
RUN apt-get install -y nodejs \
  && rm -rf /var/lib/apt/lists/*
# RUN curl -fsSL https://get.pnpm.io/install.sh | bash -

# ENV PNPM_HOME=/root/.local/share/pnpm
# ENV PATH="${PNPM_HOME}/bin:${PATH}"
ENV npm_config_cache=${SWE_TUI_CACHE_HOME}/npm
# ENV PNPM_STORE_DIR=/opt/swe-tui-cache/node/pnpm-store

# RUN mkdir -p ${npm_config_cache} ${PNPM_STORE_DIR}
RUN mkdir -p ${npm_config_cache}
# RUN pnpm config set store-dir ${PNPM_STORE_DIR} --global

RUN curl -fsSL https://bun.sh/install | bash
ENV BUN_INSTALL_CACHE_DIR=${SWE_TUI_CACHE_HOME}/bun
ENV BUN_INSTALL=/root/.bun
ENV PATH="${BUN_INSTALL}/bin:${PATH}"
RUN mkdir -p ${BUN_INSTALL_CACHE_DIR}
RUN npm install -g node-gyp