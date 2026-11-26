"""Exit 0 once rnsd's shared-instance RPC listener exists, 1 otherwise.

Used by entrypoint.sh before starting the clients of the shared instance.
It must not create an RNS.Reticulum instance: one started before rnsd has
bound the shared-instance socket takes that socket itself, and rnsd then runs
as a client without opening any interface (no radio). It does not connect
either; it only looks for the listening socket in /proc.
"""
import os
import sys

from RNS.vendor import platformutils
from RNS.vendor.configobj import ConfigObj

CONFIG = os.path.expanduser("~/.reticulum/config")


def main():
    section = ConfigObj(CONFIG).get("reticulum", {}) if os.path.isfile(CONFIG) else {}
    if platformutils.use_af_unix() and section.get("shared_instance_type", "unix") != "tcp":
        path = f"@rns/{section.get('instance_name', 'default')}/rpc"
        with open("/proc/net/unix") as f:
            return any(line.split()[-1] == path for line in f.readlines()[1:] if len(line.split()) > 7)
    port = int(section.get("instance_control_port", 37429))
    with open("/proc/net/tcp") as f:
        # local_address is hex ip:port; state 0A is LISTEN.
        return any(line.split()[1].endswith(f":{port:04X}") and line.split()[3] == "0A"
                   for line in f.readlines()[1:])


if __name__ == "__main__":
    sys.exit(0 if main() else 1)
