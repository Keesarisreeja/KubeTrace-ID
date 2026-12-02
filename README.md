# KubeTrace-ID

KubeTrace-ID correlates Kubernetes API audit events with Tetragon/eBPF process telemetry to attribute `kubectl exec` runtime activity to the originating Kubernetes identity. When the available evidence is not sufficiently discriminative, the method can abstain instead of forcing an identity assignment.

## Scope

KubeTrace-ID focuses on cross-layer attribution for Kubernetes exec activity. It is not a general-purpose intrusion-detection system.

The implementation combines:

- Kubernetes audit identity and request context;
- pod/container and session timing;
- Tetragon process execution and exit telemetry;
- process parent/child lineage;
- an interpretable candidate score;
- minimum-score and ambiguity-margin abstention.

## Repository layout

```text
cluster/            kind audit policy, RBAC and local lab workload
configs/            attribution configuration and experiment matrices
data/fixtures/       synthetic fixtures used only by automated tests
docs/               architecture, installation, protocol and troubleshooting
experiments/        live matrix runner, aggregation and threshold utilities
scripts/            environment, cluster, Tetragon, user and smoke-test scripts
src/kubetrace_id/   parsers, models, lineage, baselines, correlation and evaluation
tests/              automated regression tests
```

Runtime credentials, audit logs, Tetragon captures, generated runs and analysis outputs are intentionally excluded from version control.

## Requirements

Recommended environment:

- Ubuntu 22.04/24.04 or compatible Linux host
- Docker
- kind
- kubectl
- Helm 3
- Python 3.11+
- cgroup v2 / eBPF-capable kernel

The laboratory configuration pins a Kubernetes 1.37 kind node image and uses Tetragon 1.7.1 by default.

## Install and test

```bash
./scripts/check_environment.sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -e '.[dev]'
pytest -q
```

## Create the local laboratory

```bash
./scripts/setup_cluster.sh
./scripts/install_tetragon.sh
./scripts/deploy_lab.sh
./scripts/create_users.sh
./scripts/record_versions.sh
./scripts/smoke_test.sh
```

Do not run experiment matrices unless the smoke test confirms both Kubernetes audit capture and Tetragon runtime capture.

## Experiment phases

### Pilot

```bash
python experiments/run_matrix.py \
  --phase pilot \
  --matrix configs/experiment_matrix.yaml \
  --config configs/default.yaml \
  --only single \
  --limit 3

python experiments/run_matrix.py \
  --phase pilot \
  --matrix configs/experiment_matrix.yaml \
  --config configs/default.yaml \
  --only c2-high \
  --limit 3
```

Threshold sweeps must use pilot runs only.

### Confirmatory matrix

The frozen configuration used by the implementation is stored in `configs/locked_final.yaml`.

```bash
python experiments/run_matrix.py \
  --phase final \
  --matrix configs/experiment_matrix.yaml \
  --config configs/locked_final.yaml \
  --seed 2026
```

### Edge/control matrix

```bash
python experiments/run_matrix.py \
  --phase edge \
  --matrix configs/edge_matrix.yaml \
  --config configs/locked_final.yaml \
  --seed 2026
```

## Aggregate and analyse

```bash
mkdir -p results/final
python experiments/aggregate_results.py experiments/runs results/final/all_trial_metrics.csv
```

Keep pilot, final and edge phases separate when interpreting metrics. The CLI analysis command accepts a phase-specific metrics CSV:

```bash
python -m kubetrace_id.cli analyze <metrics.csv> --out <output-directory>
```

## Core metrics

- accuracy
- wrong-assignment rate
- coverage
- selective error
- macro-F1
- root attribution accuracy
- session reconstruction completeness
- false-association rate for negative controls
- processing latency / CPU / RSS / throughput

Wrong-assignment rate and coverage should always be interpreted together because abstention can reduce assignment risk by lowering coverage.

## Safety boundary

The supplied laboratory uses synthetic Kubernetes identities, local test workloads and harmless commands. It does not require real credentials, third-party systems, malware or public targets.

## Documentation

- [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md)
- [`docs/INSTALL.md`](docs/INSTALL.md)
- [`docs/EXPERIMENT_PROTOCOL.md`](docs/EXPERIMENT_PROTOCOL.md)
- [`docs/DATA_DICTIONARY.md`](docs/DATA_DICTIONARY.md)
- [`docs/RESULTS_GUIDE.md`](docs/RESULTS_GUIDE.md)
- [`docs/TROUBLESHOOTING.md`](docs/TROUBLESHOOTING.md)

## License

MIT
