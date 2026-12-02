#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
CFG="$ROOT/.runtime/users/kt-alice.kubeconfig"
[[ -f "$CFG" ]] || { echo "Run scripts/create_users.sh first" >&2; exit 1; }
AUDIT="$ROOT/.runtime/audit/kube-apiserver-audit.log"
BEFORE=$(wc -l < "$AUDIT" || echo 0)
TET_POD=$(kubectl -n kube-system get pods -l app.kubernetes.io/name=tetragon -o jsonpath='{.items[0].metadata.name}')
TMP=$(mktemp)
kubectl logs -n kube-system "$TET_POD" -c export-stdout -f --since=2s > "$TMP" 2>&1 &
LOGPID=$!
sleep 1
kubectl --kubeconfig="$CFG" exec -i -n kubetrace-lab kubetrace-target -c target -- sh <<'EOF'
touch /tmp/KTGT_smoke_s1
id
sleep 0.2
ls /tmp >/dev/null
exit
EOF
sleep 2
kill "$LOGPID" >/dev/null 2>&1 || true
wait "$LOGPID" 2>/dev/null || true
AFTER=$(wc -l < "$AUDIT" || echo 0)
echo "Audit lines before=$BEFORE after=$AFTER"
grep -F 'kt-alice' "$AUDIT" | tail -n 3 || { echo 'No kt-alice audit event found' >&2; exit 2; }
grep -F 'KTGT_smoke_s1' "$TMP" | head -n 2 || { echo 'No marker process observed in Tetragon capture' >&2; exit 3; }
echo "Smoke test PASS"
rm -f "$TMP"
