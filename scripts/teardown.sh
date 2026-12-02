#!/usr/bin/env bash
set -euo pipefail
CLUSTER_NAME="${CLUSTER_NAME:-kubetrace-id}"
kind delete cluster --name "$CLUSTER_NAME" || true
