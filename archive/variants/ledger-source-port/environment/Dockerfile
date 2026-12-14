FROM ubuntu:24.04

ENV DEBIAN_FRONTEND=noninteractive
ENV TZ=UTC

RUN apt-get update && apt-get install -y --no-install-recommends \
    gawk \
    python3 \
    python3-pip \
    ca-certificates \
    && rm -rf /var/lib/apt/lists/*

# Test runner for the verifier, installed at build time so that scoring needs no network.
RUN pip3 install --break-system-packages \
    pytest==8.4.1 \
    pytest-json-ctrf==0.3.5

WORKDIR /app

COPY legacy /app/legacy
COPY examples /app/examples
COPY run_examples.sh /app/run_examples.sh
RUN chmod +x /app/legacy/bin/*.sh /app/run_examples.sh && mkdir -p /app/port
