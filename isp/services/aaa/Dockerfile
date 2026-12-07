# retro-aaa: FreeRADIUS 3.2 + PostgreSQL module (Debian 13) on the pinned trixie-slim digest; psql applies schema and seeds.
ARG BASE
FROM ${BASE}
RUN printf '#!/bin/sh\nexit 101\n' > /usr/sbin/policy-rc.d && chmod +x /usr/sbin/policy-rc.d \
 && apt-get update && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends \
      freeradius freeradius-postgresql freeradius-utils postgresql-client \
 && rm -rf /var/lib/apt/lists/*
COPY start.sh /usr/local/bin/retro-start
CMD ["/usr/local/bin/retro-start"]
