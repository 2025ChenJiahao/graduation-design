#!/bin/sh
set -eu
umask 077
mkdir -p /var/lib/arterylab/tmp
# In-process queue, exclusive volume ownership, one worker only. The host
# reverse proxy is the only exposed HTTP endpoint.
exec uvicorn backend.main:app --host 0.0.0.0 --port 8765 --workers 1 --proxy-headers --forwarded-allow-ips="${ARTERYLAB_TRUSTED_PROXY:-172.29.83.2}" --no-access-log --timeout-graceful-shutdown 180
