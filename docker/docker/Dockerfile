ARG BASE_IMAGE_NAME
ARG BASE_IMAGE_TAG=latest

FROM ${BASE_IMAGE_NAME}:${BASE_IMAGE_TAG}
ARG BUGGY_COMMIT

RUN git checkout ${BUGGY_COMMIT}
RUN rm -rf .git
RUN git init
RUN git add .
RUN git commit -m "buggy commit"
