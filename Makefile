SHELL := /bin/bash
PY := .venv/bin/python
PIP := .venv/bin/pip

.PHONY: venv test check cluster tetragon lab users smoke bootstrap pilot final edge aggregate destroy

venv:
	python3 -m venv .venv
	$(PIP) install -U pip
	$(PIP) install -e '.[dev]'

check:
	./scripts/check_environment.sh

test:
	$(PY) -m pytest -q

cluster:
	./scripts/setup_cluster.sh

tetragon:
	./scripts/install_tetragon.sh

lab:
	./scripts/deploy_lab.sh

users:
	./scripts/create_users.sh

smoke:
	./scripts/smoke_test.sh

bootstrap:
	./scripts/bootstrap_all.sh

pilot:
	$(PY) experiments/run_matrix.py --phase pilot --matrix configs/experiment_matrix.yaml --config configs/default.yaml --only single --limit 3
	$(PY) experiments/run_matrix.py --phase pilot --matrix configs/experiment_matrix.yaml --config configs/default.yaml --only c2-high --limit 3

final:
	$(PY) experiments/run_matrix.py --phase final --matrix configs/experiment_matrix.yaml --config configs/locked_final.yaml --seed 2026

edge:
	$(PY) experiments/run_matrix.py --phase edge --matrix configs/edge_matrix.yaml --config configs/locked_final.yaml --seed 2026

aggregate:
	mkdir -p results/final
	$(PY) experiments/aggregate_results.py experiments/runs results/final/all_trial_metrics.csv

destroy:
	./scripts/teardown.sh
