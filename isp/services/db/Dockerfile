# retro-db: PostgreSQL 17 (Debian 13), the ISP's shared database (Phase 5 RADIUS, Phase 10 NOC), on the pinned trixie-slim digest.
ARG BASE
FROM ${BASE}
RUN printf '#!/bin/sh\nexit 101\n' > /usr/sbin/policy-rc.d && chmod +x /usr/sbin/policy-rc.d \
 && apt-get update && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends postgresql-17 \
 && rm -rf /var/lib/apt/lists/*
COPY start.sh /usr/local/bin/retro-start
CMD ["/usr/local/bin/retro-start"]
