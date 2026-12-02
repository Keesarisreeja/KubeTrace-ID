# Installation and environment setup

## Supported environment

Use a **Linux host** (Ubuntu 22.04 or 24.04 recommended) with cgroup v2, Docker, kind, kubectl, Helm and Python 3.11+.

Preferred resources: 4-8 CPU cores, 16 GB RAM, 50 GB free disk. No GPU is required.

## Reproducibility pins used by this package

- kind node: Kubernetes v1.37.0 image pinned by digest in `scripts/setup_cluster.sh`.
- Tetragon Helm chart: v1.7.1 by default; override with `TETRAGON_VERSION` only if required and record the change.

## Host tools

Install Docker using Docker's Ubuntu instructions, then verify that `docker info` works without errors. Install:

- `kind` v0.33.0 or a compatible later release;
- `kubectl` compatible with Kubernetes 1.37;
- Helm 3;
- Python 3.11+ and `venv`;
- OpenSSL.

Run:

```bash
./scripts/check_environment.sh
```

Do not proceed until failures are resolved. Warnings about RAM/disk can be accepted only if the cluster remains stable.

## Python environment

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -U pip
pip install -e '.[dev]'
pytest
```

## Build the laboratory

```bash
./scripts/setup_cluster.sh
./scripts/install_tetragon.sh
./scripts/deploy_lab.sh
./scripts/create_users.sh
./scripts/record_versions.sh
./scripts/smoke_test.sh
```

Or, after reviewing the scripts:

```bash
./scripts/bootstrap_all.sh
```

The smoke test is the first hard gate. It must show:

1. an audit event containing `kt-alice` for a pod exec request; and
2. a Tetragon runtime event containing the synthetic `KTGT_smoke_s1` marker.

If either side is missing, stop and troubleshoot before running experiments.
