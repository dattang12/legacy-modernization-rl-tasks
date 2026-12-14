FROM ubuntu:24.04

ENV DEBIAN_FRONTEND=noninteractive
ENV TZ=UTC

RUN apt-get update && apt-get install -y --no-install-recommends \
    python3 \
    python3-pip \
    ca-certificates \
    curl \
    procps \
    && rm -rf /var/lib/apt/lists/*

# Test runner for the verifier, installed at build time so that scoring needs no network.
RUN pip3 install --break-system-packages \
    pytest==8.4.1 \
    pytest-json-ctrf==0.3.5

# The legacy runtime is gone: no awk of any kind, and no package managers to bring one back.
RUN rm -f /usr/bin/mawk /usr/bin/gawk /usr/bin/awk /usr/bin/nawk /etc/alternatives/awk /etc/alternatives/nawk \
    && rm -rf /usr/bin/pip /usr/bin/pip3 /usr/bin/pip3.12 /usr/lib/python3/dist-packages/pip \
    && rm -f /usr/bin/apt /usr/bin/apt-get /usr/bin/apt-cache /usr/bin/apt-key /usr/bin/apt-mark \
       /usr/bin/dpkg /usr/bin/dpkg-deb /usr/bin/dpkg-query

WORKDIR /app

COPY legacy /app/legacy
COPY examples /app/examples
COPY run_examples.sh /app/run_examples.sh
RUN chmod +x /app/run_examples.sh && mkdir -p /app/port
