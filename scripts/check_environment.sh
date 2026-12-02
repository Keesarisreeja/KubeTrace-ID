#!/usr/bin/env bash
set -u

pass=0; warn=0; fail=0
ok(){ printf '[PASS] %s\n' "$1"; pass=$((pass+1)); }
wa(){ printf '[WARN] %s\n' "$1"; warn=$((warn+1)); }
bad(){ printf '[FAIL] %s\n' "$1"; fail=$((fail+1)); }

printf 'KubeTrace-ID environment check\n===============================\n'
[[ "$(uname -s)" == "Linux" ]] && ok "Linux host" || bad "Linux host required for the supported eBPF path"
KERNEL=$(uname -r); printf 'Kernel: %s\n' "$KERNEL"
[[ -e /sys/kernel/btf/vmlinux ]] && ok "BTF available at /sys/kernel/btf/vmlinux" || wa "BTF file not found; Tetragon may fail"
[[ -e /sys/fs/cgroup/cgroup.controllers ]] && ok "cgroup v2 detected" || wa "cgroup v2 not detected; Kubernetes 1.37 kind nodes require cgroup v2 support"

for cmd in docker kind kubectl helm python3 openssl; do
  if command -v "$cmd" >/dev/null 2>&1; then ok "$cmd available: $($cmd version 2>/dev/null | head -n1 || true)"; else bad "$cmd not found"; fi
done

if command -v docker >/dev/null 2>&1; then
  docker info >/dev/null 2>&1 && ok "Docker daemon accessible" || bad "Docker daemon not accessible (start Docker / fix permissions)"
fi

MEM_KB=$(awk '/MemTotal/ {print $2}' /proc/meminfo 2>/dev/null || echo 0)
MEM_GB=$((MEM_KB/1024/1024))
(( MEM_GB >= 16 )) && ok "RAM ${MEM_GB} GB (preferred target met)" || wa "RAM ${MEM_GB} GB; 8 GB can work but 16 GB is preferred"
FREE_GB=$(df -Pk . | awk 'NR==2 {printf "%d", $4/1024/1024}')
(( FREE_GB >= 50 )) && ok "Free disk ${FREE_GB} GB" || wa "Free disk ${FREE_GB} GB; 50 GB preferred"

printf '\nSummary: %d pass, %d warn, %d fail\n' "$pass" "$warn" "$fail"
(( fail == 0 )) || exit 2
