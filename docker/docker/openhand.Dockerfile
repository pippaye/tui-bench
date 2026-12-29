ARG IMAGE_NAME
ARG IMAGE_TAG

FROM $IMAGE_NAME:$IMAGE_TAG

RUN apt-get update && apt-get install -y \
    python3-venv \
    python3-dev \
    build-essential \
    bash \
    git \
    curl \
    ca-certificates \
    && rm -rf /var/lib/apt/lists/*

RUN python3 -m venv /opt/openhands-venv \
    && /opt/openhands-venv/bin/python -m pip install --upgrade pip \
    && /opt/openhands-venv/bin/pip install --no-cache-dir \
      openhands-agent-server==1.23.1 \
      openhands-sdk==1.23.1 \
      openhands-tools==1.23.1

RUN mkdir -p /workspace \
    && rm -rf /workspace/project \
    && ln -s /testbed /workspace/project

WORKDIR /workspace/project

ENV PATH="/opt/openhands-venv/bin:${PATH}"
ENV PYTHONUNBUFFERED=1
ENV LOG_JSON=true
ENV OPENHANDS_SUPPRESS_BANNER=1
ENV OH_CONVERSATIONS_PATH=/workspace/conversations
ENV OH_BASH_EVENTS_DIR=/workspace/bash_events
ENV OH_ENABLE_VNC=0
ENV OH_ENABLE_VS_CODE=0

ENTRYPOINT ["/opt/openhands-venv/bin/python", "-m", "openhands.agent_server"]
CMD ["--port", "8000"]
