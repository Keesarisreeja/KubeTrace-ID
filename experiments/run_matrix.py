#!/usr/bin/env python3
from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import random
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
RUNS = ROOT / "experiments" / "runs"
AUDIT_PATH = ROOT / ".runtime" / "audit" / "kube-apiserver-audit.log"
USERDIR = ROOT / ".runtime" / "users"


def utcnow():
    return datetime.now(timezone.utc)


def iso(dt):
    return dt.isoformat().replace("+00:00", "Z")


def safe_id(text: str) -> str:
    return "".join(c if c.isalnum() or c in "_.-" else "-" for c in text)


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def deterministic_trial_seed(base_seed: int, condition: str, rep: int) -> int:
    digest = hashlib.sha256(f"{base_seed}:{condition}:{rep}".encode()).digest()
    return int.from_bytes(digest[:8], "big")


def get_tetragon_pod() -> str:
    cmd = [
        "kubectl", "-n", "kube-system", "get", "pods",
        "-l", "app.kubernetes.io/name=tetragon",
        "-o", "jsonpath={.items[0].metadata.name}",
    ]
    return subprocess.check_output(cmd, text=True).strip()


def audit_offset() -> int:
    try:
        return AUDIT_PATH.stat().st_size
    except FileNotFoundError:
        return 0


def copy_audit_since(offset: int, dest: Path) -> None:
    with AUDIT_PATH.open("rb") as src:
        src.seek(offset)
        data = src.read()
    dest.write_bytes(data)


def _interactive_commands(marker: str, scenario: str, command_pause: float) -> list[str]:
    commands = [
        f"touch /tmp/{marker}",
        "id >/dev/null",
        f"sleep {command_pause}",
        "ls /tmp >/dev/null",
    ]
    if scenario == "nested-child":
        commands += ["sh -c 'id >/dev/null; sleep 0.15; uname -s >/dev/null'"]
    elif scenario == "background-child":
        commands += ["sh -c 'sleep 0.40 >/dev/null 2>&1 &'", "sleep 0.60"]
    commands += [
        f"sleep {command_pause}",
        "uname -s >/dev/null",
        f"sleep {command_pause}",
        "cat /etc/os-release >/dev/null",
        f"sleep {command_pause}",
        "true",
        "exit",
    ]
    return commands


async def run_session(
    *, username: str, session_id: str, trial_id: str, pod: str, namespace: str,
    container: str, start_delay: float, command_pause: float = 0.35,
    command_mode: str = "interactive", scenario: str = "standard",
) -> dict:
    await asyncio.sleep(start_delay)
    cfg = USERDIR / f"{username}.kubeconfig"
    if not cfg.exists():
        raise FileNotFoundError(f"Missing {cfg}; run scripts/create_users.sh")
    marker = f"KTGT_{trial_id}_{session_id}"
    base = ["kubectl", f"--kubeconfig={cfg}", "exec", "-n", namespace, pod, "-c", container]
    started = utcnow()

    if command_mode == "direct":
        script = "; ".join([
            f"touch /tmp/{marker}",
            "id >/dev/null",
            f"sleep {command_pause}",
            "uname -s >/dev/null",
            f"sleep {command_pause}",
            "cat /etc/os-release >/dev/null",
            "true",
        ])
        proc = await asyncio.create_subprocess_exec(
            *base, "--", "sh", "-c", script,
            stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE,
        )
        stdout, stderr = await proc.communicate()
    else:
        cmd = base[:]
        cmd.insert(cmd.index("exec") + 1, "-i")
        cmd += ["--", "sh"]
        proc = await asyncio.create_subprocess_exec(
            *cmd, stdin=asyncio.subprocess.PIPE,
            stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE,
        )
        assert proc.stdin is not None
        for line in _interactive_commands(marker, scenario, command_pause):
            proc.stdin.write((line + "\n").encode())
            await proc.stdin.drain()
            await asyncio.sleep(0.05)
        proc.stdin.close()
        stdout, stderr = await proc.communicate()

    ended = utcnow()
    return {
        "session_id": session_id,
        "username": username,
        "scheduled_delay_seconds": start_delay,
        "started_at": iso(started),
        "ended_at": iso(ended),
        "marker": marker,
        "command_mode": command_mode,
        "scenario": scenario,
        "target_pod": pod,
        "returncode": proc.returncode,
        "stderr": stderr.decode(errors="replace")[-2000:],
    }


async def run_noise_session(*, trial_id: str, pod: str, namespace: str, container: str, start_delay: float = 0.1) -> dict:
    """Create a same-pod runtime tree that has no kt-* research identity."""
    await asyncio.sleep(start_delay)
    cmd = ["kubectl", "exec", "-i", "-n", namespace, pod, "-c", container, "--", "sh"]
    started = utcnow()
    proc = await asyncio.create_subprocess_exec(
        *cmd, stdin=asyncio.subprocess.PIPE,
        stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE,
    )
    marker = f"KTNOISE_{trial_id}_noise1"
    assert proc.stdin is not None
    for line in [f"touch /tmp/{marker}", "id >/dev/null", "sleep 0.35", "ls / >/dev/null", "exit"]:
        proc.stdin.write((line + "\n").encode())
        await proc.stdin.drain()
        await asyncio.sleep(0.05)
    proc.stdin.close()
    stdout, stderr = await proc.communicate()
    return {
        "session_id": "noise1", "username": "__NO_USER__",
        "started_at": iso(started), "ended_at": iso(utcnow()),
        "marker": marker, "returncode": proc.returncode,
        "stderr": stderr.decode(errors="replace")[-2000:],
    }


async def execute_trial(condition: dict, rep: int, matrix: dict, *, phase: str, config_path: Path, base_seed: int) -> Path:
    RUNS.mkdir(parents=True, exist_ok=True)
    trial_seed = deterministic_trial_seed(base_seed, condition["name"], rep)
    rng = random.Random(trial_seed)
    trial_id = safe_id(f"{phase}-{condition['name']}-r{rep:02d}-{int(time.time()*1000)%100000000}")
    trial_dir = RUNS / trial_id
    trial_dir.mkdir(parents=True)
    ns = matrix["namespace"]
    pod = matrix["pod"]
    container = matrix["container"]
    n = int(condition["concurrency"])
    all_users = list(matrix["users"])
    rng.shuffle(all_users)
    users = all_users[:n]
    gap = float(condition.get("start_gap_seconds", 0.0))
    command_mode = condition.get("command_mode", matrix.get("command_mode", "interactive"))
    scenario = condition.get("scenario", "standard")

    tetragon_pod = get_tetragon_pod()
    tetragon_path = trial_dir / "tetragon.jsonl"
    tet_fh = tetragon_path.open("wb")
    tet = subprocess.Popen(
        ["kubectl", "logs", "-n", "kube-system", tetragon_pod, "-c", "export-stdout", "-f", "--since=2s"],
        stdout=tet_fh, stderr=subprocess.PIPE,
    )
    await asyncio.sleep(1.0)
    start = utcnow()
    offset = audit_offset()

    tasks = []
    for i, user in enumerate(users, 1):
        tasks.append(asyncio.create_task(run_session(
            username=user, session_id=f"s{i}", trial_id=trial_id,
            pod=pod, namespace=ns, container=container,
            start_delay=(i - 1) * gap,
            command_mode=command_mode, scenario=scenario,
        )))

    noise_task = None
    if condition.get("include_noise", False):
        noise_task = asyncio.create_task(run_noise_session(
            trial_id=trial_id, pod=pod, namespace=ns, container=container,
            start_delay=float(condition.get("noise_start_delay_seconds", 0.1)),
        ))

    control_task = None
    if condition.get("include_control_pod", False):
        control_user = all_users[n % len(all_users)]
        control_task = asyncio.create_task(run_session(
            username=control_user, session_id="control1", trial_id=trial_id,
            pod=condition.get("control_pod", "kubetrace-control"),
            namespace=ns, container=container,
            start_delay=float(condition.get("control_start_delay_seconds", 0.08)),
            command_mode="interactive", scenario="standard",
        ))

    session_records = await asyncio.gather(*tasks)
    noise_record = await noise_task if noise_task is not None else None
    control_record = await control_task if control_task is not None else None
    await asyncio.sleep(2.0)
    end = utcnow()
    tet.terminate()
    try:
        tet.wait(timeout=3)
    except subprocess.TimeoutExpired:
        tet.kill(); tet.wait(timeout=2)
    tet_fh.close()
    audit_path = trial_dir / "audit.jsonl"
    copy_audit_since(offset, audit_path)

    manifest = {
        "trial_id": trial_id,
        "phase": phase,
        "condition": condition["name"],
        "concurrency": n,
        "overlap": condition.get("overlap", "unknown"),
        "start_gap_seconds": gap,
        "command_mode": command_mode,
        "scenario": scenario,
        "trial_seed": trial_seed,
        "user_order": users,
        "namespace": ns,
        "pod": pod,
        "container": container,
        "username_prefix": "kt-",
        "trial_started_at": iso(start),
        "trial_ended_at": iso(end),
        "analysis_config": str(config_path.relative_to(ROOT) if config_path.is_relative_to(ROOT) else config_path),
        "analysis_config_sha256": sha256_file(config_path),
        "sessions": session_records,
        "noise_session": noise_record,
        "control_pod_session": control_record,
        "instrumentation_note": "KTGT/KTNOISE markers are used only to construct ground truth and are excluded from evaluation metrics and correlation features.",
    }
    manifest_path = trial_dir / "manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    hashes = {
        "audit.jsonl": sha256_file(audit_path),
        "tetragon.jsonl": sha256_file(tetragon_path),
        "manifest.json": sha256_file(manifest_path),
        "analysis_config": sha256_file(config_path),
    }
    (trial_dir / "raw_sha256.json").write_text(json.dumps(hashes, indent=2) + "\n", encoding="utf-8")

    failures = [s for s in session_records if s["returncode"] != 0]
    if noise_record and noise_record["returncode"] != 0:
        failures.append(noise_record)
    if control_record and control_record["returncode"] != 0:
        failures.append(control_record)
    if failures:
        raise RuntimeError(f"One or more kubectl exec sessions failed: {failures}")
    return trial_dir


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--matrix", default=str(ROOT / "configs" / "experiment_matrix.yaml"))
    ap.add_argument("--config", default=str(ROOT / "configs" / "default.yaml"), help="correlation config used for replay/evaluation")
    ap.add_argument("--phase", choices=["pilot", "final", "edge"], default="pilot")
    ap.add_argument("--seed", type=int, default=2026, help="base seed used for reproducible user-order randomisation")
    ap.add_argument("--only", help="comma-separated condition names")
    ap.add_argument("--limit", type=int, default=0, help="maximum total trials (0=all)")
    ap.add_argument("--skip-replay", action="store_true")
    args = ap.parse_args()

    matrix_path = Path(args.matrix).resolve()
    config_path = Path(args.config).resolve()
    if not config_path.exists():
        raise FileNotFoundError(config_path)
    if args.phase == "final" and config_path.name != "locked_final.yaml":
        raise SystemExit("FINAL phase requires --config configs/locked_final.yaml. Freeze the pilot-selected settings first.")

    matrix = yaml.safe_load(matrix_path.read_text(encoding="utf-8"))
    only = set(args.only.split(",")) if args.only else None
    plan = []
    for cond in matrix["conditions"]:
        if only and cond["name"] not in only:
            continue
        for rep in range(1, int(cond["repetitions"]) + 1):
            plan.append((cond, rep))
    if args.limit:
        plan = plan[:args.limit]
    print(f"Phase: {args.phase}; config: {config_path}; planned trials: {len(plan)}")
    for idx, (cond, rep) in enumerate(plan, 1):
        print(f"[{idx}/{len(plan)}] {cond['name']} repetition {rep}")
        trial_dir = asyncio.run(execute_trial(
            cond, rep, matrix, phase=args.phase,
            config_path=config_path, base_seed=args.seed,
        ))
        print(f" captured {trial_dir}")
        if not args.skip_replay:
            subprocess.run([
                sys.executable, "-m", "kubetrace_id.cli", "replay", str(trial_dir),
                "--config", str(config_path),
            ], cwd=ROOT, check=True)


if __name__ == "__main__":
    main()
