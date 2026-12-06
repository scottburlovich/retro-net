# retro-news: INN 2 (Debian 13 inn2; Alpine has no INN) on the pinned debian:trixie-slim digest.
ARG BASE
FROM ${BASE}
RUN printf '#!/bin/sh\nexit 101\n' > /usr/sbin/policy-rc.d && chmod +x /usr/sbin/policy-rc.d \
 && apt-get update && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends inn2 \
 && rm -rf /var/lib/apt/lists/*
COPY start.sh /usr/local/bin/retro-start
CMD ["/usr/local/bin/retro-start"]
