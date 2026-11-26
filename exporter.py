import logging
import sys
import time
import RNS
from prometheus_client import Counter, Gauge, start_http_server

PORT = 9123
INTERVAL = 15

logging.basicConfig(stream=sys.stderr, level=logging.INFO,
                    format="[%(asctime)s] [exporter] %(levelname)s: %(message)s",
                    datefmt="%Y-%m-%d %H:%M:%S")
log = logging.getLogger("rnsd-exporter")

# Same config dir as rnsd, and insist on joining it rather than starting our own:
# with require_shared_instance the constructor raises before bringing up any
# configured interface, so the exporter never opens the radio itself.
try:
    r = RNS.Reticulum(configdir=None, require_shared_instance=True, loglevel=RNS.LOG_ERROR)
except Exception as e:
    log.error("could not join the rnsd shared instance: %s: %s", type(e).__name__, e)
    sys.exit(2)

# Per-interface numeric/boolean fields returned by RNS.Reticulum.get_interface_stats(),
# named after the real keys used in RNS/Reticulum.py.
INTERFACE_FIELDS = {
    "rxb": "Bytes received",
    "txb": "Bytes transmitted",
    "arxb": "Announce bytes received",
    "atxb": "Announce bytes transmitted",
    "arxc": "Announces received",
    "atxc": "Announces transmitted",
    "prxb": "Path request bytes received",
    "ptxb": "Path request bytes transmitted",
    "prxc": "Path requests received",
    "ptxc": "Path requests transmitted",
    "txdrp": "Transmit drops",
    "txdrb": "Transmit dropped bytes",
    "tx_stalled": "Transmit currently stalled (1/0)",
    "txbuffered": "Packets currently buffered for transmit",
    "rxs": "Current receive speed, bytes/s",
    "txs": "Current transmit speed, bytes/s",
    "arxs": "Current announce receive speed, bytes/s",
    "atxs": "Current announce transmit speed, bytes/s",
    "prxs": "Current path request receive speed, bytes/s",
    "ptxs": "Current path request transmit speed, bytes/s",
    "incoming_announce_frequency": "Incoming announce frequency, Hz",
    "outgoing_announce_frequency": "Outgoing announce frequency, Hz",
    "incoming_pr_frequency": "Incoming path request frequency, Hz",
    "outgoing_pr_frequency": "Outgoing path request frequency, Hz",
    "announce_rate_target": "Configured announce rate target",
    "announce_rate_penalty": "Current announce rate penalty",
    "announce_rate_grace": "Configured announce rate grace period",
    "held_announces": "Announces currently held back",
    "burst_active": "Announce ingress burst currently active (1/0)",
    "burst_activated": "Unix timestamp the current announce burst was activated",
    "burst_count": "Announce burst count, if supported by the interface",
    "pr_burst_active": "Path request ingress burst currently active (1/0)",
    "pr_burst_activated": "Unix timestamp the current path request burst was activated",
    "pr_burst_count": "Path request burst count, if supported by the interface",
    "status": "Interface online (1/0)",
    "mode": "RNS.Interfaces interface mode constant",
    "gravity": "Interface gravity value",
    "announces_to_internal": "Announces routed to internal interfaces",
    "protocol_violations": "Protocol violations seen on this interface",
    "ifac_violations": "Interface Access Code violations seen on this interface",
    "packet_filter_hits": "Packets rejected by the packet filter",
    "mtu": "Interface hardware MTU",
    "bitrate": "Configured or negotiated interface bitrate, bits/s",
    "peers": "Connected peers, for interfaces that track them",
    "announce_queue": "Announces currently queued",
    "blocked_ips": "Blocked IP addresses, for interfaces that track them",
    "airtime_short": "Short-term airtime utilisation ratio",
    "airtime_long": "Long-term airtime utilisation ratio",
    "channel_load_short": "Short-term channel load ratio",
    "channel_load_long": "Long-term channel load ratio",
    "noise_floor": "Last reported noise floor, dBm",
    "interference": "Last reported interference level",
    "cpu_temp": "Reported CPU temperature, for interfaces that expose it",
    "cpu_load": "Reported CPU load, for interfaces that expose it",
    "mem_load": "Reported memory load, for interfaces that expose it",
    "battery_percent": "Reported battery percentage, for interfaces that expose it",
    # Added in rns 1.6.
    "frxb": "Filtered bytes received",
    "ftxb": "Filtered bytes transmitted",
    "frxs": "Current filtered receive speed, bits/s",
    "ftxs": "Current filtered transmit speed, bits/s",
    "afrxc": "Received announces dropped by the announce filter",
    "rssi": "RSSI of the last received packet, dBm, for radio interfaces",
    "snr": "SNR of the last received packet, dB, for radio interfaces",
    "signal_quality": "Signal quality of the last received packet, percent, for radio interfaces",
    "frequency": "Radio frequency, Hz, for radio interfaces",
    "bandwidth": "Radio bandwidth, Hz, for radio interfaces",
    "txpower": "Radio transmit power, dBm, for radio interfaces",
    "sf": "LoRa spreading factor, for radio interfaces",
    "cr": "LoRa coding rate, for radio interfaces",
}

# Transport-wide numeric fields returned alongside "interfaces" by get_interface_stats(),
# named after the real keys on RNS.Transport.
TRANSPORT_FIELDS = {
    "rxb": "Total bytes received",
    "txb": "Total bytes transmitted",
    "rxs": "Current aggregate receive speed, bytes/s",
    "txs": "Current aggregate transmit speed, bytes/s",
    "arxb": "Total announce bytes received",
    "atxb": "Total announce bytes transmitted",
    "arxs": "Current announce receive speed, bytes/s",
    "atxs": "Current announce transmit speed, bytes/s",
    "arxf": "Announce receive frequency, Hz",
    "atxf": "Announce transmit frequency, Hz",
    "prxb": "Total path request bytes received",
    "ptxb": "Total path request bytes transmitted",
    "prxs": "Current path request receive speed, bytes/s",
    "ptxs": "Current path request transmit speed, bytes/s",
    "prxf": "Path request receive frequency, Hz",
    "ptxf": "Path request transmit frequency, Hz",
    "rxpps": "Receive packets per second",
    "txpps": "Transmit packets per second",
    "rxqt": "Total inbound queue length",
    "rxqd": "Inbound data queue length",
    "rxqa": "Inbound announce queue length",
    "rxqp": "Inbound path request queue length",
    "rxqil": "Inbound interface link queue length",
    "rxqtd": "Total inbound queue drops",
    "rxqdd": "Inbound data queue drops",
    "rxqad": "Inbound announce queue drops",
    "rxqpd": "Inbound path request queue drops",
    "rxqild": "Inbound interface link queue drops",
    "tqpressure": "Total inbound queue pressure ratio",
    "dqpressure": "Inbound data queue pressure ratio",
    "aqpressure": "Inbound announce queue pressure ratio",
    "pqpressure": "Inbound path request queue pressure ratio",
    "ilqpressure": "Inbound interface link queue pressure ratio",
    "transport_uptime": "Seconds since Transport started, if transport is enabled",
    "rss": "Resident memory size of the rnsd process, bytes (requires psutil)",
    # Added in rns 1.6.
    "lrxb": "Total link traffic bytes received",
    "ltxb": "Total link traffic bytes transmitted",
    "lrxs": "Current link traffic receive speed, bits/s",
    "ltxs": "Current link traffic transmit speed, bits/s",
    "frxb": "Total filtered bytes received",
    "ftxb": "Total filtered bytes transmitted",
    "frxs": "Current filtered receive speed, bits/s",
    "ftxs": "Current filtered transmit speed, bits/s",
    "rxpkts": "Total packets received",
    "txpkts": "Total packets transmitted",
    "arxpkts": "Total announces received",
    "atxpkts": "Total announces transmitted",
    "prxpkts": "Total path requests received",
    "ptxpkts": "Total path requests transmitted",
    "tpcount": "Paths in the path table",
    "unupcount": "Paths in the path table that have not been used",
}

# Metric suffixes that differ from the stats key rnsd returns. The metric names
# are used by the dashboards, so they stay as they are.
INTERFACE_STATS_KEYS = {
    "tx_stalled": "txstalled",
}

interface_gauges = {
    field: Gauge(f"rns_interface_{field}", f"{help_text} (per interface)", ["interface"])
    for field, help_text in INTERFACE_FIELDS.items()
}
transport_gauges = {
    field: Gauge(f"rns_transport_{field}", help_text)
    for field, help_text in TRANSPORT_FIELDS.items()
}

link_count        = Gauge("rns_link_count", "Total entries in the link table (RNS.Transport.link_count)")
active_link_count = Gauge("rns_active_link_count", "Validated/active entries in the link table (RNS.Transport.active_link_count)")
lowest_bitrate    = Gauge("rns_lowest_interface_bitrate", "Bitrate of the slowest currently online interface, bits/s")
medium_path_timeout = Gauge("rns_medium_path_timeout", "Estimated reasonable minimum path request timeout, seconds")
blackholed_identities = Gauge("rns_blackholed_identities", "Number of blackholed identities")

path_table_entries    = Gauge("rns_path_table_entries", "Total known paths")
path_table_by_iface   = Gauge("rns_path_table_entries_by_interface", "Known paths by egress interface", ["interface"])
path_table_hops_avg   = Gauge("rns_path_table_hops_avg", "Average hop count across known paths")
path_table_hops_max   = Gauge("rns_path_table_hops_max", "Maximum hop count across known paths")

rate_table_entries    = Gauge("rns_rate_table_entries", "Destinations currently tracked for announce rate limiting")
rate_table_violations = Gauge("rns_rate_table_violations", "Summed rate_violations across tracked destinations")
rate_table_blocked    = Gauge("rns_rate_table_blocked", "Destinations currently blocked due to rate limiting")

exporter_up           = Gauge("rns_exporter_up", "1 if the last collection from rnsd succeeded, 0 if it failed")
exporter_last_success = Gauge("rns_exporter_last_success_timestamp_seconds",
                              "Unix time of the last successful collection; stops advancing if collection hangs")
exporter_errors       = Counter("rns_exporter_collection_errors", "Collections from rnsd that raised an exception")


# Label sets written to each labelled gauge by the last complete collection,
# and by the one in progress. Anything not written again is removed, so a
# renamed or removed interface stops exporting its last value.
_exported = {}
_seen = {}


def set_numeric(gauge, value, *labels):
    if value is None:
        return
    if isinstance(value, bool):
        value = 1 if value else 0
    if not isinstance(value, (int, float)):
        return
    if labels:
        gauge.labels(*labels).set(value)
        _seen.setdefault(gauge, set()).add(labels)
    else:
        gauge.set(value)


def remove_stale_series():
    for gauge, previous in _exported.items():
        for labels in previous - _seen.get(gauge, set()):
            gauge.remove(*labels)
    _exported.clear()
    _exported.update(_seen)


def collect():
    _seen.clear()
    stats = r.get_interface_stats()
    if stats is None:
        # Since rns 1.6 the RPC helpers log and return None/[]/0 on failure
        # instead of raising; without stats the collection is not usable.
        raise RuntimeError("rnsd returned no interface stats (shared-instance RPC failed, see the RNS error above)")

    for iface in stats.get("interfaces", []):
        name = iface.get("short_name") or iface.get("name", "?")
        for field, gauge in interface_gauges.items():
            set_numeric(gauge, iface.get(INTERFACE_STATS_KEYS.get(field, field)), name)

    for field, gauge in transport_gauges.items():
        set_numeric(gauge, stats.get(field))

    link_count.set(r.get_link_count())
    active_link_count.set(r.get_active_link_count())
    set_numeric(lowest_bitrate, r.get_lowest_interface_bitrate())
    set_numeric(medium_path_timeout, r.get_medium_path_timeout())
    blackholed_identities.set(len(r.get_blackholed_identities()))

    paths = r.get_path_table()
    path_table_entries.set(len(paths))
    hops_by_iface = {}
    all_hops = []
    for p in paths:
        hops = p.get("hops", 0)
        hops_by_iface.setdefault(p.get("interface", "?"), []).append(hops)
        all_hops.append(hops)
    for iface, hops in hops_by_iface.items():
        set_numeric(path_table_by_iface, len(hops), iface)
    path_table_hops_avg.set(sum(all_hops) / len(all_hops) if all_hops else 0)
    path_table_hops_max.set(max(all_hops) if all_hops else 0)

    rates = r.get_rate_table()
    rate_table_entries.set(len(rates))
    rate_table_violations.set(sum(e.get("rate_violations", 0) for e in rates))
    now = time.time()
    rate_table_blocked.set(sum(1 for e in rates if e.get("blocked_until", 0) > now))

    # Only prune after a complete collection: a failed RPC must not drop series.
    remove_stale_series()


def main():
    start_http_server(PORT)
    log.info("serving metrics on :%d", PORT)
    last_error = None
    while True:
        try:
            collect()
            exporter_up.set(1)
            exporter_last_success.set_to_current_time()
            if last_error is not None:
                log.info("collection recovered")
            last_error = None
        except Exception as e:
            # Keep serving: whether rnsd itself is gone is decided by the
            # entrypoint, which watches the rnsd process and exits non-zero.
            exporter_up.set(0)
            exporter_errors.inc()
            error = f"{type(e).__name__}: {e}"
            if error != last_error:
                log.exception("collection failed: %s", error)
            else:
                log.error("collection failed again: %s", error)
            last_error = error
        time.sleep(INTERVAL)


if __name__ == "__main__":
    main()
