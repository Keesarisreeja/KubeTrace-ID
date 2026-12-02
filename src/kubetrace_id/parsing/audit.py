from __future__ import annotations

from collections import defaultdict
from datetime import timedelta
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlparse

from kubetrace_id.io import iter_jsonl
from kubetrace_id.models import AuditSession, parse_dt


def _bool(values: list[str] | None) -> bool | None:
    if not values:
        return None
    return values[0].lower() in {"true", "1", "yes"}


def _exec_target(event: dict) -> tuple[str | None, str | None, str | None, list[str], bool | None, bool | None]:
    obj = event.get("objectRef") or {}
    namespace = obj.get("namespace")
    pod = obj.get("name")
    sub = obj.get("subresource")
    uri = event.get("requestURI") or ""
    parsed = urlparse(uri)
    qs = parse_qs(parsed.query, keep_blank_values=True)
    if not namespace or not pod:
        parts = [unquote(x) for x in parsed.path.split("/") if x]
        # /api/v1/namespaces/{ns}/pods/{pod}/exec
        try:
            ni = parts.index("namespaces")
            pi = parts.index("pods")
            namespace = namespace or parts[ni + 1]
            pod = pod or parts[pi + 1]
        except (ValueError, IndexError):
            pass
    if sub != "exec" and not parsed.path.endswith("/exec"):
        return None, None, None, [], None, None
    container = (qs.get("container") or [None])[0]
    command = [unquote(x) for x in qs.get("command", [])]
    return namespace, pod, container, command, _bool(qs.get("tty")), _bool(qs.get("stdin"))


def parse_audit_sessions(path: str | Path, username_prefix: str | None = "kt-") -> list[AuditSession]:
    grouped: dict[str, list[dict]] = defaultdict(list)
    for event in iter_jsonl(path):
        namespace, pod, _, _, _, _ = _exec_target(event)
        if not namespace or not pod:
            continue
        user = (event.get("user") or {}).get("username", "")
        if username_prefix and not user.startswith(username_prefix):
            continue
        audit_id = event.get("auditID")
        if audit_id:
            grouped[audit_id].append(event)

    sessions: list[AuditSession] = []
    for audit_id, events in grouped.items():
        # Prefer a late stage for response status, but preserve request start time.
        priority = {"ResponseComplete": 3, "ResponseStarted": 2, "RequestReceived": 1}
        chosen = max(events, key=lambda e: priority.get(e.get("stage", ""), 0))
        ns, pod, container, command, tty, stdin = _exec_target(chosen)
        if not ns or not pod:
            continue
        starts = [parse_dt(e.get("requestReceivedTimestamp")) for e in events]
        starts = [x for x in starts if x is not None]
        start_ts = min(starts) if starts else parse_dt(chosen.get("stageTimestamp"))
        if start_ts is None:
            continue
        complete = [e for e in events if e.get("stage") == "ResponseComplete"]
        end_ts = None
        if complete:
            stamps = [parse_dt(e.get("stageTimestamp")) for e in complete]
            stamps = [x for x in stamps if x is not None]
            end_ts = max(stamps) if stamps else None
        if end_ts is not None and end_ts < start_ts:
            end_ts = start_ts + timedelta(milliseconds=1)
        user = chosen.get("user") or {}
        source_ips = chosen.get("sourceIPs") or []
        code = (chosen.get("responseStatus") or {}).get("code")
        sessions.append(
            AuditSession(
                audit_id=audit_id,
                username=user.get("username", ""),
                groups=list(user.get("groups") or []),
                namespace=ns,
                pod=pod,
                container=container,
                command=command,
                tty=tty,
                stdin=stdin,
                start_ts=start_ts,
                end_ts=end_ts,
                source_ip=source_ips[0] if source_ips else None,
                response_code=int(code) if isinstance(code, (int, float)) else None,
                stages=sorted({str(e.get("stage", "")) for e in events if e.get("stage")}),
            )
        )
    return sorted(sessions, key=lambda s: (s.start_ts, s.audit_id))
