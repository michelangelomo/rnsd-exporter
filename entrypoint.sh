#!/bin/sh
set -e

rnsd &
rnsd_pid=$!

until python exporter.py; do
    if ! kill -0 "$rnsd_pid" 2>/dev/null; then
        echo "rnsd exited unexpectedly, aborting" >&2
        exit 1
    fi
    echo "rnsd shared instance not ready yet, retrying exporter in 2s..." >&2
    sleep 2
done
