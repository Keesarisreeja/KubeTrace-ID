#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
OUT="$ROOT/results/environment"
mkdir -p "$OUT"
{
  date -u +'%Y-%m-%dT%H:%M:%SZ'
  uname -a
  echo '--- python'; python3 --version 2>/dev/null || true
  echo '--- python packages'; python3 -m pip freeze 2>/dev/null || true
  echo '--- docker'; docker version 2>/dev/null || true
  echo '--- kind'; kind version 2>/dev/null || true
  echo '--- kubectl'; kubectl version 2>/dev/null || true
  echo '--- helm'; helm version 2>/dev/null || true
  echo '--- kubernetes nodes'; kubectl get nodes -o wide 2>/dev/null || true
  echo '--- lab images'; kubectl -n kubetrace-lab get pods -o jsonpath='{range .items[*]}{.metadata.name}{" "}{range .status.containerStatuses[*]}{.imageID}{" "}{end}{"\n"}{end}' 2>/dev/null || true
  echo '--- helm tetragon'; helm list -n kube-system 2>/dev/null || true
  echo '--- tetragon images'; kubectl -n kube-system get ds tetragon -o jsonpath='{range .spec.template.spec.containers[*]}{.name}{"="}{.image}{"\n"}{end}' 2>/dev/null || true
  echo '--- git'; git rev-parse HEAD 2>/dev/null || true
  git status --short 2>/dev/null || true
} > "$OUT/versions.txt"
echo "$OUT/versions.txt"
