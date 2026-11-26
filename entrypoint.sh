#!/bin/sh
# Runs as PID 1. Starts rnsd and the exporter, forwards SIGTERM/SIGINT to
# both, and exits only after rnsd has exited, so rnsd can detach from its
# interfaces and save its state. An RNode serves one host at a time and
# refuses new hosts for up to a minute after an unclean disconnect, so a
# SIGKILL at the end of the grace period takes the radio off the air.
#
# A trap is used instead of tini: tini only signals its direct child, so this
# script would still have to forward the signal and wait for rnsd. busybox ash
# reaps exited children as they exit, which covers the other thing tini would
# add.
#
# The loop polls with `kill -0` once a second instead of using `wait -n`:
# busybox's `wait -n` misses a child that exited before it was called (the
# exporter does exactly that when rnsd is not listening yet).

rnsd_pid=
exporter_pid=
stopping=

log() { echo "entrypoint: $*" >&2; }
alive() { [ -n "$1" ] && kill -0 "$1" 2>/dev/null; }

stop() {
    stopping=1
    log "received $1, stopping exporter and rnsd"
    for pid in $exporter_pid $rnsd_pid; do kill -TERM "$pid" 2>/dev/null; done
}
trap 'stop SIGTERM' TERM
trap 'stop SIGINT' INT

start_exporter() {
    python exporter.py &
    exporter_pid=$!
}

rnsd &
rnsd_pid=$!
start_exporter
# A signal that arrived before the PIDs were known was not forwarded.
[ -n "$stopping" ] && stop "early signal"

# `sleep & wait` rather than a bare sleep: a trapped signal interrupts `wait`
# immediately, but would only run after a foreground sleep finished.
while alive "$rnsd_pid"; do
    if [ -z "$stopping" ] && ! alive "$exporter_pid"; then
        wait "$exporter_pid"
        log "exporter exited with status $?, restarting it in 2s"
        sleep 2 & wait $!
        [ -z "$stopping" ] && start_exporter
    fi
    sleep 1 & wait $!
done
wait "$rnsd_pid"
rnsd_status=$?

if alive "$exporter_pid"; then
    kill -TERM "$exporter_pid" 2>/dev/null
    wait "$exporter_pid"
fi

if [ -n "$stopping" ]; then
    log "rnsd stopped with status $rnsd_status, exiting"
    exit "$rnsd_status"
fi
log "rnsd exited unexpectedly with status $rnsd_status, exiting non-zero so the container is restarted"
[ "$rnsd_status" -ne 0 ] && exit "$rnsd_status"
exit 1
