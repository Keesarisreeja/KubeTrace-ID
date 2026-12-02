from __future__ import annotations

from datetime import timedelta

from kubetrace_id.lineage import LineageIndex
from kubetrace_id.models import AttributionResult, AuditSession, RuntimeEvent


def _same_target(s: AuditSession, e: RuntimeEvent) -> bool:
    if s.namespace != e.namespace or s.pod != e.pod:
        return False
    return not (s.container and e.container and s.container != e.container)


def _assign_roots(events, sessions, selector, method):
    idx = LineageIndex(events)
    root_decisions = {}
    for root_id in idx.roots():
        e = idx.by_id[root_id]
        candidates = [s for s in sessions if _same_target(s, e)]
        chosen = selector(e, candidates)
        if chosen is None:
            root_decisions[root_id] = AttributionResult(root_id, method, None, None, None, None, None, True, "no-compatible-session", len(candidates), root_exec_id=root_id)
        else:
            score = 1.0 / (1.0 + abs((e.timestamp - chosen.start_ts).total_seconds()))
            root_decisions[root_id] = AttributionResult(root_id, method, chosen.username, chosen.audit_id, score, None, None, False, "baseline-selection", len(candidates), root_exec_id=root_id)
    out=[]
    for e in events:
        rid = idx.root_id(e.exec_id)
        rr = root_decisions[rid]
        if e.exec_id == rid:
            out.append(rr)
        else:
            out.append(AttributionResult(e.exec_id, method, rr.predicted_user, rr.predicted_session, rr.score, None, None, rr.abstained, "inherited-from-root:"+rr.reason, rr.candidate_count, root_exec_id=rid, inherited=True))
    return out


def nearest_timestamp(events: list[RuntimeEvent], sessions: list[AuditSession]) -> list[AttributionResult]:
    def select(e, candidates):
        if not candidates:
            return None
        return min(candidates, key=lambda s: (abs((e.timestamp-s.start_ts).total_seconds()), s.audit_id))
    return _assign_roots(events, sessions, select, "baseline-nearest-time")


def windowed(events: list[RuntimeEvent], sessions: list[AuditSession], max_open: float = 30.0, grace: float = 0.75) -> list[AttributionResult]:
    def select(e, candidates):
        within=[]
        for s in candidates:
            start=s.start_ts-timedelta(seconds=grace)
            end=(s.end_ts or s.start_ts+timedelta(seconds=max_open))+timedelta(seconds=grace)
            if start <= e.timestamp <= end:
                within.append(s)
        if not within:
            return None
        return min(within, key=lambda s: (abs((e.timestamp-s.start_ts).total_seconds()), s.audit_id))
    return _assign_roots(events, sessions, select, "baseline-pod-window")
