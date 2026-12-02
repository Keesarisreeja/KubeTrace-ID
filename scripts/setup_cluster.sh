#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
CLUSTER_NAME="${CLUSTER_NAME:-kubetrace-id}"
KIND_NODE_IMAGE="${KIND_NODE_IMAGE:-kindest/node:v1.37.0@sha256:a1ed56cfb0e7b93589bdf97c8cd566405a265939e3620fc4f5de89adff580ae5}"
AUDIT_DIR="$ROOT/.runtime/audit"
AUDIT_POLICY="$ROOT/cluster/audit-policy.yaml"
CONFIG="$ROOT/.runtime/kind-config.yaml"
mkdir -p "$AUDIT_DIR" "$ROOT/.runtime/users"
touch "$AUDIT_DIR/kube-apiserver-audit.log"
chmod 666 "$AUDIT_DIR/kube-apiserver-audit.log" || true

cat > "$CONFIG" <<EOF
kind: Cluster
apiVersion: kind.x-k8s.io/v1alpha4
nodes:
  - role: control-plane
    extraMounts:
      - hostPath: /proc
        containerPath: /procHost
      - hostPath: ${AUDIT_POLICY}
        containerPath: /etc/kubernetes/policies/audit-policy.yaml
        readOnly: true
      - hostPath: ${AUDIT_DIR}
        containerPath: /var/log/kubernetes
    kubeadmConfigPatches:
      - |
        kind: ClusterConfiguration
        apiServer:
          extraArgs:
            audit-log-path: /var/log/kubernetes/kube-apiserver-audit.log
            audit-policy-file: /etc/kubernetes/policies/audit-policy.yaml
            audit-log-maxage: "7"
            audit-log-maxbackup: "2"
            audit-log-maxsize: "100"
          extraVolumes:
            - name: audit-policy
              hostPath: /etc/kubernetes/policies/audit-policy.yaml
              mountPath: /etc/kubernetes/policies/audit-policy.yaml
              readOnly: true
              pathType: File
            - name: audit-log
              hostPath: /var/log/kubernetes
              mountPath: /var/log/kubernetes
              readOnly: false
              pathType: DirectoryOrCreate
EOF

if kind get clusters | grep -qx "$CLUSTER_NAME"; then
  echo "Cluster $CLUSTER_NAME already exists. Delete it first with scripts/teardown.sh if you need a clean rebuild."
else
  kind create cluster --name "$CLUSTER_NAME" --image "$KIND_NODE_IMAGE" --config "$CONFIG"
fi
kubectl cluster-info --context "kind-${CLUSTER_NAME}"
kubectl version
printf '\nAudit log host path: %s\n' "$AUDIT_DIR/kube-apiserver-audit.log"
