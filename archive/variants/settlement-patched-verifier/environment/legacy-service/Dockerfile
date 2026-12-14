# The legacy NIGHTSETL host. The agent can submit runs to it over HTTP but
# cannot see inside it.
FROM ubuntu:24.04

ENV DEBIAN_FRONTEND=noninteractive
ENV TZ=UTC

RUN apt-get update && apt-get install -y --no-install-recommends \
    gawk \
    python3 \
    && rm -rf /var/lib/apt/lists/*

COPY legacy /opt/nightsetl
COPY server.py /opt/server.py
RUN chmod +x /opt/nightsetl/bin/*.sh

EXPOSE 8080
CMD ["python3", "/opt/server.py"]
