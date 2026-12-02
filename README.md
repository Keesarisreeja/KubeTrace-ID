# KubeTrace-ID

**Ambiguity-aware cross-layer attribution of Kubernetes `exec` activity using Kubernetes audit logs and Tetragon/eBPF telemetry.**

[![Tests](https://github.com/Keesarisreeja/KubeTrace-ID/actions/workflows/tests.yml/badge.svg)](https://github.com/Keesarisreeja/KubeTrace-ID/actions/workflows/tests.yml)
[![Python](https://img.shields.io/badge/Python-3.11%2B-blue)](https://www.python.org/)
[![License](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)

KubeTrace-ID is a research prototype for reconstructing the identity behind runtime activity initiated through Kubernetes `pods/exec`. It joins **control-plane identity evidence** from Kubernetes audit events with **runtime process evidence** from Tetragon/eBPF, reconstructs process lineage, scores competing identity candidates, and can **abstain** when the evidence is too ambiguous to justify a reliable attribution.

The project is intentionally narrow: it evaluates identity attribution for Kubernetes `exec` sessions in a controlled local laboratory. It is **not** presented as a general-purpose intrusion-detection product.

---

## Why this project exists

Kubernetes audit logs can identify the authenticated principal that requested an `exec` operation, while runtime telemetry can reveal the processes that subsequently execute inside a container. The difficult part is reliably connecting those two evidence layers when sessions overlap, multiple users act concurrently, or process timing alone is ambiguous.

KubeTrace-ID addresses that attribution gap with an interpretable, reproducible pipeline built around:

- Kubernetes API audit identity and request context;
- Tetragon process-execution and process-exit telemetry;
- pod, container, command and temporal context;
- parent/child process lineage reconstruction;
- transparent candidate scoring;
- a minimum-score threshold;
- an ambiguity-margin threshold;
- explicit abstention rather than forced attribution when evidence is insufficient.

### Research question implemented by the artefact

> To what extent can Kubernetes audit evidence and eBPF/Tetragon runtime telemetry be correlated to attribute container runtime activity to the originating Kubernetes identity under varying levels of concurrent `exec` activity and temporal overlap?

---

## System architecture

```text
┌──────────────────────────┐          ┌────────────────────────────┐
│ Kubernetes API server    │          │ Kubernetes worker/container│
│                          │          │                            │
│ authenticated exec       │          │ shell + child processes   │
│ request                  │          │                            │
└────────────┬─────────────┘          └──────────────┬─────────────┘
             │                                       │
             ▼                                       ▼
┌──────────────────────────┐          ┌────────────────────────────┐
│ Kubernetes audit log     │          │ Tetragon/eBPF telemetry   │
│                          │          │                            │
│ user                     │          │ process_exec               │
│ verb/subresource         │          │ process_exit               │
│ pod / namespace          │          │ pid / parent / binary      │
│ timestamps               │          │ pod/container metadata     │
└────────────┬─────────────┘          └──────────────┬─────────────┘
             │                                       │
             └──────────────────┬────────────────────┘
                                ▼
                    ┌──────────────────────┐
                    │ Parsing + normalise  │
                    └──────────┬───────────┘
                               ▼
                    ┌──────────────────────┐
                    │ Session reconstruction│
                    │ + process lineage    │
                    └──────────┬───────────┘
                               ▼
                    ┌──────────────────────┐
                    │ Candidate scoring    │
                    │ time / command /     │
                    │ window / metadata /  │
                    │ duration             │
                    └──────────┬───────────┘
                               ▼
                 ┌────────────────────────────┐
                 │ score + ambiguity decision │
                 └──────────┬───────────┬─────┘
                            │           │
                      confident      ambiguous
                            │           │
                            ▼           ▼
                      USER LABEL     ABSTAIN
                            │           │
                            └─────┬─────┘
                                  ▼
                         Ground-truth evaluation
```

For the detailed design rationale and evidence flow, see [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md).

---

## Core attribution logic

For each reconstructed runtime session, KubeTrace-ID evaluates plausible audit-derived identity candidates. The final configuration combines five interpretable components:

| Component | Final weight | Purpose |
|---|---:|---|
| Temporal proximity | 0.30 | Rewards alignment between audit and runtime timing |
| Command similarity | 0.20 | Compares expected and observed command context |
| Session-window consistency | 0.15 | Rewards runtime activity within the candidate session window |
| Metadata consistency | 0.05 | Uses compatible pod/container context |
| Duration consistency | 0.30 | Helps separate otherwise similar overlapping sessions |

The confirmatory configuration is frozen in [`configs/locked_final.yaml`](configs/locked_final.yaml):

```yaml
minimum_score: 0.55
minimum_margin: 0.12
```

A candidate is accepted only when it clears the minimum score and is sufficiently separated from the next-best candidate. Otherwise, the system abstains. This is deliberate: for identity attribution, an explicit unresolved result can be safer and more defensible than a confident but incorrect assignment.

---

## Repository structure

```text
.github/workflows/      CI tests on supported Python versions
cluster/                kind audit policy, RBAC and local laboratory workload
configs/                default, frozen-final and experiment configurations
data/fixtures/          synthetic regression fixtures only
docs/                   architecture, installation, protocol and result guidance
experiments/            matrix runner, aggregation and pilot-threshold utilities
scripts/                preflight, cluster, Tetragon, user and smoke-test tooling
src/kubetrace_id/       parsers, models, lineage, baselines, correlation and evaluation
tests/                  automated unit/integration-style regression tests
```

Generated runtime credentials, audit captures, Tetragon captures, local experiment runs and generated result directories are intentionally excluded from Git through [`.gitignore`](.gitignore). The repository therefore contains the **reproducible implementation and synthetic software-verification fixtures**, not machine-specific credentials or raw local runtime artefacts.

---

## Main modules

| Module | Responsibility |
|---|---|
| `parsing/audit.py` | Parse Kubernetes audit JSONL into normalised exec-session evidence |
| `parsing/tetragon.py` | Parse Tetragon JSONL process telemetry |
| `lineage.py` | Reconstruct process ancestry and session roots |
| `correlation.py` | Score candidate identities and apply ambiguity-aware attribution |
| `baselines.py` | Transparent comparison methods and forced-decision ablation |
| `ground_truth.py` | Read machine-generated trial manifests and expected labels |
| `evaluation.py` | Compute attribution, coverage, error and reconstruction metrics |
| `analysis.py` | Aggregate analysis outputs and statistical summaries |
| `pipeline.py` | Orchestrate parsing, reconstruction, attribution and evaluation |
| `cli.py` | Command-line interface for reproducible analysis |

---

## Experimental design

The experiment matrix is designed to test attribution under increasing ambiguity rather than only under ideal single-user conditions.

Primary conditions vary:

- **Concurrency:** 1, 2, 3 and 5 identities;
- **Temporal overlap:** none, low, medium and high where applicable;
- **Repeated trials:** generated from deterministic experiment definitions;
- **Ground truth:** recorded by the experiment harness rather than manually inferred after collection.

The repository also includes an edge/control matrix for scenarios such as background children, nested children, noise and alternate command modes.

See:

- [`configs/experiment_matrix.yaml`](configs/experiment_matrix.yaml)
- [`configs/edge_matrix.yaml`](configs/edge_matrix.yaml)
- [`docs/EXPERIMENT_PROTOCOL.md`](docs/EXPERIMENT_PROTOCOL.md)

### Methods compared

The evaluation code supports four relevant attribution views:

1. **Nearest-time baseline** — forces the temporally closest plausible audit session.
2. **Pod/window baseline** — uses pod/session-window context without the full scoring model.
3. **KubeTrace-ID** — full ambiguity-aware method with abstention.
4. **Session-lineage forced ablation** — uses the richer evidence path but removes abstention to separate evidence quality from the risk/coverage effect of abstention.

This separation is important: it prevents improved wrong-assignment rate from being interpreted without also considering how much activity the method chose not to label.

---

## Reproducibility quick start

### 1. Host requirements

Recommended:

- Ubuntu 22.04 or 24.04, or a compatible Linux host;
- Python 3.11+;
- Docker;
- kind;
- kubectl;
- Helm 3;
- cgroup v2;
- an eBPF-capable kernel with BTF support.

The laboratory configuration targets Kubernetes 1.37 and Tetragon 1.7.1 by default.

### 2. Preflight and Python environment

```bash
git clone https://github.com/Keesarisreeja/KubeTrace-ID.git
cd KubeTrace-ID

./scripts/check_environment.sh

python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -e '.[dev]'
pytest -q
```

Do not continue to the experiment matrix if the software tests or environment preflight fail.

### 3. Build the isolated local lab

```bash
./scripts/setup_cluster.sh
./scripts/install_tetragon.sh
./scripts/deploy_lab.sh
./scripts/create_users.sh
./scripts/record_versions.sh
./scripts/smoke_test.sh
```

The smoke test is the main feasibility gate. It verifies that the local test operation produces both:

- authenticated Kubernetes audit evidence; and
- corresponding Tetragon runtime telemetry.

### 4. Pilot phase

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

Threshold exploration must be restricted to pilot runs:

```bash
python experiments/tune_thresholds.py experiments/runs/<pilot-run> ...
```

The confirmatory thresholds are then frozen in `configs/locked_final.yaml` before final evaluation.

### 5. Confirmatory experiment

```bash
python experiments/run_matrix.py \
  --phase final \
  --matrix configs/experiment_matrix.yaml \
  --config configs/locked_final.yaml \
  --seed 2026
```

### 6. Edge/control experiment

```bash
python experiments/run_matrix.py \
  --phase edge \
  --matrix configs/edge_matrix.yaml \
  --config configs/locked_final.yaml \
  --seed 2026
```

### 7. Aggregate and analyse

```bash
mkdir -p results/final
python experiments/aggregate_results.py \
  experiments/runs \
  results/final/all_trial_metrics.csv

python -m kubetrace_id.cli analyze \
  results/final/all_trial_metrics.csv \
  --out results/final/analysis
```

Pilot, confirmatory and edge runs should remain logically separated when interpreting results.

---

## Automated verification

The repository contains synthetic fixtures for software verification only. They are not presented as dissertation experiment results.

Run the complete regression suite with:

```bash
pytest -q
```

The suite checks:

- audit parsing;
- Tetragon parsing;
- configuration loading;
- lineage reconstruction;
- candidate scoring;
- abstention behaviour;
- ground-truth handling;
- evaluation metrics;
- CLI behaviour;
- end-to-end pipeline behaviour;
- experiment hardening assumptions.

GitHub Actions repeats compilation and testing on Python 3.11 and 3.12 for every push and pull request.

---

## Evaluation metrics

KubeTrace-ID does not rely on accuracy alone. The evaluation layer reports metrics suited to selective identity attribution:

| Metric | Why it matters |
|---|---|
| Accuracy | Overall correctness against known ground truth |
| Wrong-assignment rate | Directly measures incorrect identity attribution |
| Coverage | Fraction of eligible activity receiving an identity label |
| Selective error | Error among non-abstained assignments |
| Macro-F1 | Balances per-class attribution performance |
| Root attribution accuracy | Measures correctness at reconstructed session roots |
| Session reconstruction completeness | Tests whether expected session structure was recovered |
| False-association rate | Measures incorrect association in negative/control cases |
| Processing latency | Captures analysis overhead |
| RSS delta | Approximates memory overhead |
| Throughput | Supports practical performance interpretation |

**Wrong-assignment rate and coverage must be interpreted together.** A system can reduce wrong assignments simply by refusing to classify difficult cases, so the repository intentionally exposes both dimensions.

See [`docs/RESULTS_GUIDE.md`](docs/RESULTS_GUIDE.md) for the intended interpretation workflow.

---

## Reproducibility and quality controls

The implementation includes the following controls to reduce common experimental and reporting weaknesses:

- deterministic experiment definitions;
- machine-generated ground truth;
- explicit pilot/final separation;
- frozen confirmatory thresholds;
- two transparent baselines;
- a forced-decision ablation;
- stratification by concurrency and temporal overlap;
- explicit abstention and ambiguity handling;
- raw-evidence preservation in local experiment directories;
- generated outputs separated from source code;
- automated parser, lineage, correlation and evaluation tests;
- environment/version capture;
- local smoke-test gating before full experiments;
- dedicated edge/control scenarios;
- safe teardown tooling.

---

## Safety, ethics and data handling

This repository is intended for **defensive research in an isolated local Kubernetes laboratory**.

The supplied experiment uses:

- synthetic Kubernetes identities;
- local test workloads;
- harmless shell commands such as `id`, `true`, `ls`, `uname`, `touch` and controlled sleeps;
- locally generated audit and telemetry data.

It does **not** require malware, credential theft, public targets, unauthorised third-party systems or real personal data.

Runtime kubeconfigs, certificates, keys, logs and generated experiment directories are excluded from Git. Do not commit live credentials or telemetry containing information from production systems.

---

## Limitations

The repository deliberately does not claim more than the experiment supports. Important boundaries include:

- the principal scope is Kubernetes `pods/exec` activity rather than all Kubernetes attack paths;
- the evaluation uses a controlled local cluster rather than a production multi-node estate;
- attribution depends on the availability and quality of both audit and runtime telemetry;
- high-overlap sessions can remain genuinely ambiguous;
- abstention improves attribution safety at the cost of lower coverage;
- eBPF/Tetragon behaviour is kernel- and environment-dependent;
- results from this laboratory should not be interpreted as universal production performance.

These constraints are part of the design rather than hidden failure cases: unresolved evidence is surfaced explicitly instead of converted into unjustified certainty.

---

## Documentation map

| Document | Purpose |
|---|---|
| [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) | Component design, evidence flow and attribution rationale |
| [`docs/INSTALL.md`](docs/INSTALL.md) | Installation and laboratory setup |
| [`docs/EXPERIMENT_PROTOCOL.md`](docs/EXPERIMENT_PROTOCOL.md) | Pilot/final protocol, variables and repeatable execution |
| [`docs/DATA_DICTIONARY.md`](docs/DATA_DICTIONARY.md) | Input, intermediate and output field definitions |
| [`docs/RESULTS_GUIDE.md`](docs/RESULTS_GUIDE.md) | Aggregation, metric interpretation and reporting guidance |
| [`docs/TROUBLESHOOTING.md`](docs/TROUBLESHOOTING.md) | Common environment and telemetry problems |

---

## Useful commands

```bash
# Run tests
make test

# Run the synthetic demo
./scripts/run_demo.sh

# Check environment
./scripts/check_environment.sh

# Bootstrap the local lab
./scripts/bootstrap_all.sh

# Smoke-test cross-layer telemetry
./scripts/smoke_test.sh

# Record tool/environment versions
./scripts/record_versions.sh

# Tear down the lab
./scripts/teardown.sh
```

---

## Clean-repository policy

This repository intentionally excludes machine-specific and generated material. Before committing, verify that none of the following are present:

```text
.runtime/
experiments/runs/
results/
data/generated/
*.kubeconfig
*.pem
*.key
*.crt
.env*
*.log
__pycache__/
.pytest_cache/
.DS_Store
```

The corresponding exclusions are maintained in [`.gitignore`](.gitignore).

---

## License

Released under the [MIT License](LICENSE).
