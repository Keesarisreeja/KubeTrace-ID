from __future__ import annotations

from pathlib import Path
from dataclasses import asdict
from datetime import timedelta
import time
import psutil

from kubetrace_id.baselines import nearest_timestamp, windowed
from kubetrace_id.config import load_config
from kubetrace_id.correlation import attribute_lineage
from kubetrace_id.evaluation import metrics
from kubetrace_id.ground_truth import resolve_markers
from kubetrace_id.io import read_json, write_json, write_jsonl
from kubetrace_id.models import parse_dt
from kubetrace_id.parsing.audit import parse_audit_sessions
from kubetrace_id.parsing.tetragon import parse_tetragon_events


def process_trial(trial_dir: str | Path, config_path: str | Path | None = None) -> dict:
    trial = Path(trial_dir)
    cfg = load_config(config_path)
    manifest = read_json(trial / "manifest.json")
    sessions = parse_audit_sessions(trial / "audit.jsonl", username_prefix=manifest.get("username_prefix", "kt-"))
    events = parse_tetragon_events(trial / "tetragon.jsonl", manifest["namespace"], manifest["pod"])
    # A log follower can include a small amount of activity immediately before capture started.
    # Restrict runtime events to this trial window plus a short grace period.
    t0 = parse_dt(manifest.get("trial_started_at"))
    t1 = parse_dt(manifest.get("trial_ended_at"))
    if t0 and t1:
        lo, hi = t0 - timedelta(seconds=2), t1 + timedelta(seconds=2)
        events = [e for e in events if lo <= e.timestamp <= hi]
    users = {s["session_id"]: s["username"] for s in manifest["sessions"]}
    truth, marker_resolutions = resolve_markers(events, users)

    process = psutil.Process()
    method_fns = {
        "baseline-nearest-time": lambda: nearest_timestamp(events, sessions),
        "baseline-pod-window": lambda: windowed(events, sessions, cfg["correlation"]["max_open_session_seconds"], cfg["correlation"]["window_grace_seconds"]),
        "session-lineage-forced": lambda: attribute_lineage(events, sessions, cfg, method="session-lineage-forced", abstain=False),
        "kubetrace-id": lambda: attribute_lineage(events, sessions, cfg, method="kubetrace-id", abstain=True),
    }
    methods = {}
    perf = {}
    for name, fn in method_fns.items():
        cpu0 = sum(process.cpu_times()[:2])
        rss0 = process.memory_info().rss
        wall0 = time.perf_counter()
        methods[name] = fn()
        wall1 = time.perf_counter()
        cpu1 = sum(process.cpu_times()[:2])
        rss1 = process.memory_info().rss
        perf[name] = {
            "processing_ms": (wall1 - wall0) * 1000.0,
            "process_cpu_ms": (cpu1 - cpu0) * 1000.0,
            "rss_mb_after": rss1 / (1024 * 1024),
            "rss_delta_mb": (rss1 - rss0) / (1024 * 1024),
            "events_per_second": (len(events) / max(wall1 - wall0, 1e-9)),
        }
    out_dir = trial / "processed"
    out_dir.mkdir(exist_ok=True)
    write_jsonl(out_dir / "audit_sessions.jsonl", [s.to_dict() for s in sessions])
    write_jsonl(out_dir / "runtime_events.jsonl", [e.to_dict() for e in events])
    write_jsonl(out_dir / "ground_truth.jsonl", [g.to_dict() for g in truth])
    write_json(out_dir / "marker_resolutions.json", [asdict(r) for r in marker_resolutions])

    summary = {"trial_id": manifest.get("trial_id"), "sessions_detected": len(sessions), "runtime_events": len(events), "truth_events": len(truth), "methods": {}}
    for name, preds in methods.items():
        write_jsonl(out_dir / f"predictions_{name}.jsonl", [p.to_dict() for p in preds])
        summary["methods"][name] = metrics(preds, truth)
        summary["methods"][name].update(perf[name])
    write_json(out_dir / "summary.json", summary)
    return summary
