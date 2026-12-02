# Troubleshooting

## Tetragon pod fails

Run:

```bash
kubectl -n kube-system get pods -l app.kubernetes.io/name=tetragon
kubectl -n kube-system describe ds/tetragon
kubectl -n kube-system logs -l app.kubernetes.io/name=tetragon -c tetragon --tail=100
```

Check `/sys/kernel/btf/vmlinux`, Linux/cgroup-v2 support, and that kind was created with `/proc` mounted to `/procHost`. The Helm install passes `tetragon.hostProcPath=/procHost`.

## No Tetragon JSON in smoke test

Confirm the `export-stdout` container exists:

```bash
kubectl -n kube-system get pods -l app.kubernetes.io/name=tetragon -o jsonpath='{.items[0].spec.containers[*].name}'
```

Then inspect recent output:

```bash
kubectl logs -n kube-system -l app.kubernetes.io/name=tetragon -c export-stdout --since=30s | head
```

## No audit events

Check:

```bash
ls -l .runtime/audit/kube-apiserver-audit.log
grep 'pods/.*/exec' .runtime/audit/kube-apiserver-audit.log | tail
```

If the file is empty, inspect the API server manifest inside the kind node and confirm the audit flags/mounts were applied.

## User cannot exec

```bash
kubectl --kubeconfig=.runtime/users/kt-alice.kubeconfig auth can-i create pods --subresource=exec -n kubetrace-lab
```

If false, reapply `cluster/rbac.yaml` and recreate user certificates.

## Marker not found

The marker is an external `touch` process. If the image or command path changes, verify manually:

```bash
kubectl exec -n kubetrace-lab kubetrace-target -- which touch
```

Do not replace the marker with a shell builtin such as `echo`, because a builtin may not generate a separate `execve` event.

## Experiments include previous events

Each trial starts a fresh log follower and the replay code also restricts events to the manifest time window. Do not concatenate raw files manually.
