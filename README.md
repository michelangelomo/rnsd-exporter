# rnsd-exporter

rnsd-exporter is an opinionated Docker image that launches the RNS (Reticulum Network Stack) daemon and a Prometheus metrics exporter using RPC calls with the official `RNS` Python library.

## Using locally

1. Adjust your `config.example` accordingly
2. Run the entire stack using `docker compose up --build`
3. Dashboards are at `http://localhost:3000`