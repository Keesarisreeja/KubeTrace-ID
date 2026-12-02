#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
kubectl apply -f "$ROOT/cluster/workload.yaml"
kubectl apply -f "$ROOT/cluster/rbac.yaml"
kubectl wait -n kubetrace-lab --for=condition=Ready pod/kubetrace-target --timeout=120s
kubectl wait -n kubetrace-lab --for=condition=Ready pod/kubetrace-control --timeout=120s
kubectl get pods -n kubetrace-lab -o wide
