# rnsd-exporter

rnsd-exporter is an opinionated Docker image that launches the RNS (Reticulum Network Stack) daemon and a Prometheus metrics exporter using RPC calls with the official `RNS` Python library.

## Using locally

1. Adjust your `config.example` accordingly
2. Run the entire stack using `docker compose up --build`
3. Dashboards are at `http://localhost:3000`

rnsd's state (transport identity, path table, known destinations) is kept in the `rnsd-storage` volume, and the NomadNet node's state (identity, LXMF router state, pages and files under `~/.nomadnetwork/storage`) in the `nomadnet-storage` volume, so both survive restarts and rebuilds. `docker compose down -v` deletes them, and the node comes back with new identities and new addresses.

`rns_exporter_up` is 0 when the last collection from rnsd failed, and `rns_exporter_last_success_timestamp_seconds` stops advancing if collection fails or hangs. Alert on `time() - rns_exporter_last_success_timestamp_seconds > 60` to catch both.

## Running on Kubernetes

An RNode serves one host at a time, and its radio only runs while a host is attached. If the host disappears without detaching, the board refuses new hosts for up to about a minute. Any overlap or unclean stop therefore takes the radio off the air. When rnsd gets SIGTERM, the container detaches the radio and saves rnsd's state before exiting. The Deployment has to give it the chance:

- **`replicas: 1`.** A second pod would connect to the radio, and the radio would never answer it.
- **`strategy: type: Recreate`.** A rolling update starts the new pod while the old one still owns the radio. The new rnsd then logs `RNode detect timed out over TCP`.
- **A persistent volume on `/home/rnsd/.reticulum/storage`.** Without it, every new pod gets a new transport identity and an empty path table. The mesh keeps routing through a node that no longer exists until the old paths expire. Use a `ReadWriteOnce` block-backed volume: rnsd keeps an SQLite database there, and SQLite does not cope well with network filesystems. The image runs as UID/GID 1000, so set `fsGroup: 1000` to make the volume writable.
- **A persistent volume on `/home/rnsd/.nomadnetwork/storage`** as well. Otherwise the NomadNet node gets a new identity, and so a new address, on every start.
- **`terminationGracePeriodSeconds` long enough for rnsd to detach.** With the AutoInterface from `config.example` a clean stop takes about 1.5 seconds. Detaching an RNode over TCP adds a 0.5 second pause and a few radio commands. 60 seconds leaves room for that and for saving a large path table. If the pod is still killed at the end of the grace period, the radio is left attached.

Mount the config read-only (for example from a ConfigMap with `subPath: config`). rnsd only writes below `storage/` and `interfaces/`.

Don't add a liveness probe on `/metrics`: restarting the pod because the exporter failed would also drop the radio. If rnsd itself dies, the container exits non-zero and Kubernetes restarts it anyway.

On rns 1.6.1, the first start on an empty volume generates network stamps and uses noticeably more CPU for a while. Later starts reuse the stamps from storage.

[`examples/kubernetes.yaml`](examples/kubernetes.yaml) is a minimal Deployment and PersistentVolumeClaim that follows these rules.
