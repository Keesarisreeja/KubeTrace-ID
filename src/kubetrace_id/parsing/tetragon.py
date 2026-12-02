from __future__ import annotations

from pathlib import Path

from kubetrace_id.io import iter_jsonl
from kubetrace_id.models import RuntimeEvent, parse_dt


def parse_tetragon_events(
    path: str | Path,
    namespace: str | None = None,
    pod: str | None = None,
) -> list[RuntimeEvent]:
    """Parse Tetragon process lifecycle JSON.

    `process_exec` records create RuntimeEvent objects. Matching `process_exit`
    records are then joined by exec_id to provide end_timestamp, allowing the
    attribution model to compare runtime process lifetime with the API exec
    session lifetime.
    """
    execs: dict[str, RuntimeEvent] = {}
    exits: dict[str, object] = {}
    for raw in iter_jsonl(path):
        if raw.get("process_exit"):
            proc = (raw["process_exit"] or {}).get("process") or {}
            eid = proc.get("exec_id")
            ts = parse_dt(raw.get("time"))
            if eid and ts:
                exits[str(eid)] = ts
            continue
        block = raw.get("process_exec")
        if not block:
            continue
        proc = block.get("process") or {}
        pod_meta = proc.get("pod") or {}
        ns = pod_meta.get("namespace") or ""
        pname = pod_meta.get("name") or ""
        if namespace and ns != namespace:
            continue
        if pod and pname != pod:
            continue
        container = (pod_meta.get("container") or {}).get("name")
        exec_id = proc.get("exec_id")
        if not exec_id:
            continue
        parent = proc.get("parent_exec_id") or (block.get("parent") or {}).get("exec_id")
        ts = parse_dt(raw.get("time") or proc.get("start_time"))
        if ts is None:
            continue
        execs[str(exec_id)] = RuntimeEvent(
            exec_id=str(exec_id),
            parent_exec_id=str(parent) if parent else None,
            timestamp=ts,
            end_timestamp=None,
            namespace=ns,
            pod=pname,
            container=container,
            binary=str(proc.get("binary") or ""),
            arguments=str(proc.get("arguments") or proc.get("args") or ""),
            uid=int(proc["uid"]) if isinstance(proc.get("uid"), int) else None,
            pid=int(proc["pid"]) if isinstance(proc.get("pid"), int) else None,
            node_name=raw.get("node_name"),
        )
    for eid, end_ts in exits.items():
        if eid in execs:
            execs[eid].end_timestamp = end_ts
    return sorted(execs.values(), key=lambda e: (e.timestamp, e.exec_id))
