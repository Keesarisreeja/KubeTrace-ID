#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
"$ROOT/scripts/check_environment.sh"
"$ROOT/scripts/setup_cluster.sh"
"$ROOT/scripts/install_tetragon.sh"
"$ROOT/scripts/deploy_lab.sh"
"$ROOT/scripts/create_users.sh"
"$ROOT/scripts/record_versions.sh"
"$ROOT/scripts/smoke_test.sh"
