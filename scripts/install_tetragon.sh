#!/usr/bin/env bash
set -euo pipefail
TETRAGON_VERSION="${TETRAGON_VERSION:-1.7.1}"
helm repo add cilium https://helm.cilium.io >/dev/null 2>&1 || true
helm repo update
if helm status tetragon -n kube-system >/dev/null 2>&1; then
  helm upgrade tetragon cilium/tetragon -n kube-system --version "$TETRAGON_VERSION" \
    --set tetragon.hostProcPath=/procHost
else
  helm install tetragon cilium/tetragon -n kube-system --version "$TETRAGON_VERSION" \
    --set tetragon.hostProcPath=/procHost
fi
kubectl rollout status -n kube-system ds/tetragon --timeout=180s
kubectl get pods -n kube-system -l app.kubernetes.io/name=tetragon -o wide
