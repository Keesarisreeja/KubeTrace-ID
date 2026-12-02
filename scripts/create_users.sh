#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
USERDIR="$ROOT/.runtime/users"
mkdir -p "$USERDIR"
USERS=(kt-alice kt-bob kt-carol kt-dave kt-erin)
GROUP=kubetrace-research
CTX=$(kubectl config current-context)
SERVER=$(kubectl config view --minify -o jsonpath='{.clusters[0].cluster.server}')
CA_DATA=$(kubectl config view --raw --minify -o jsonpath='{.clusters[0].cluster.certificate-authority-data}')
CA_FILE="$USERDIR/cluster-ca.crt"
echo "$CA_DATA" | base64 -d > "$CA_FILE"

for u in "${USERS[@]}"; do
  key="$USERDIR/${u}.key"
  csr="$USERDIR/${u}.csr"
  cert="$USERDIR/${u}.crt"
  cfg="$USERDIR/${u}.kubeconfig"
  openssl genrsa -out "$key" 2048 >/dev/null 2>&1
  openssl req -new -key "$key" -out "$csr" -subj "/CN=${u}/O=${GROUP}" >/dev/null 2>&1
  reqname="${u}-$(date +%s)-$RANDOM"
  reqb64=$(base64 < "$csr" | tr -d '\n')
  cat <<EOF | kubectl apply -f - >/dev/null
apiVersion: certificates.k8s.io/v1
kind: CertificateSigningRequest
metadata:
  name: ${reqname}
spec:
  request: ${reqb64}
  signerName: kubernetes.io/kube-apiserver-client
  expirationSeconds: 86400
  usages:
    - client auth
EOF
  kubectl certificate approve "$reqname" >/dev/null
  for _ in $(seq 1 30); do
    CRT=$(kubectl get csr "$reqname" -o jsonpath='{.status.certificate}' 2>/dev/null || true)
    [[ -n "$CRT" ]] && break
    sleep .2
  done
  [[ -n "${CRT:-}" ]] || { echo "No signed certificate for $u" >&2; exit 1; }
  echo "$CRT" | base64 -d > "$cert"
  kubectl config --kubeconfig="$cfg" set-cluster kubetrace --server="$SERVER" --certificate-authority="$CA_FILE" --embed-certs=true >/dev/null
  kubectl config --kubeconfig="$cfg" set-credentials "$u" --client-certificate="$cert" --client-key="$key" --embed-certs=true >/dev/null
  kubectl config --kubeconfig="$cfg" set-context kubetrace --cluster=kubetrace --user="$u" --namespace=kubetrace-lab >/dev/null
  kubectl config --kubeconfig="$cfg" use-context kubetrace >/dev/null
  chmod 600 "$cfg" "$key"
  kubectl delete csr "$reqname" >/dev/null
  echo "created $cfg"
done

echo "Testing RBAC..."
for u in "${USERS[@]}"; do
  printf '%-12s ' "$u"
  kubectl --kubeconfig="$USERDIR/${u}.kubeconfig" auth can-i create pods --subresource=exec -n kubetrace-lab
done
