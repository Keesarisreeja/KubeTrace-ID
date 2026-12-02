from __future__ import annotations

import math
import os
from dataclasses import dataclass
from datetime import timedelta

from kubetrace_id.lineage import LineageIndex
from kubetrace_id.models import AttributionResult, AuditSession, RuntimeEvent


def _basename(value: str) -> str:
    return os.path.basename(value or "").strip()


def command_similarity(session: AuditSession, event: RuntimeEvent) -> float:
    if not session.command:
        return 0.5
    observed = _basename(event.binary)
    requested = _basename(session.command[0])
    if not observed or not requested:
        return 0.5
    if observed == requested:
        return 1.0
    # Common shell aliases/paths should be treated as compatible.
    shells = {"sh", "bash", "ash", "dash", "zsh"}
    if observed in shells and requested in shells:
        return 0.95
    return 0.0


def time_score(session: AuditSession, event: RuntimeEvent, scale: float) -> float:
    delta = abs((event.timestamp - session.start_ts).total_seconds())
    return math.exp(-delta / max(scale, 1e-6))


def window_score(session: AuditSession, event: RuntimeEvent, max_open: float, grace: float) -> float:
    start = session.start_ts - timedelta(seconds=grace)
    end = (session.end_ts or session.start_ts + timedelta(seconds=max_open)) + timedelta(seconds=grace)
    if start <= event.timestamp <= end:
        return 1.0
    distance = min(abs((event.timestamp - start).total_seconds()), abs((event.timestamp - end).total_seconds()))
    return math.exp(-distance / max(grace, 0.25)) * 0.25



def duration_score(session: AuditSession, event: RuntimeEvent, scale: float) -> float:
    if session.end_ts is None or event.end_timestamp is None:
        return 0.5
    delta = abs((event.end_timestamp - session.end_ts).total_seconds())
    return math.exp(-delta / max(scale, 1e-6))

def metadata_score(session: AuditSession, event: RuntimeEvent) -> float:
    if session.namespace != event.namespace or session.pod != event.pod:
        return 0.0
    if session.container and event.container and session.container != event.container:
        return 0.25
    return 1.0


def compatible(session: AuditSession, event: RuntimeEvent, max_open: float, grace: float) -> bool:
    if session.namespace != event.namespace or session.pod != event.pod:
        return False
    if session.container and event.container and session.container != event.container:
        return False
    start = session.start_ts - timedelta(seconds=grace)
    end = (session.end_ts or session.start_ts + timedelta(seconds=max_open)) + timedelta(seconds=grace)
    return start <= event.timestamp <= end


@dataclass(slots=True)
class ScoredCandidate:
    session: AuditSession
    score: float
    features: dict[str, float]


def score_candidates(event: RuntimeEvent, sessions: list[AuditSession], cfg: dict) -> list[ScoredCandidate]:
    c = cfg["correlation"]
    weights = c["weights"]
    out: list[ScoredCandidate] = []
    for s in sessions:
        if not compatible(s, event, c["max_open_session_seconds"], c["window_grace_seconds"]):
            continue
        features = {
            "time": time_score(s, event, c["time_scale_seconds"]),
            "command": command_similarity(s, event),
            "window": window_score(s, event, c["max_open_session_seconds"], c["window_grace_seconds"]),
            "metadata": metadata_score(s, event),
            "duration": duration_score(s, event, c.get("duration_scale_seconds", 1.5)),
        }
        score = sum(float(weights[k]) * features[k] for k in features)
        out.append(ScoredCandidate(s, score, features))
    return sorted(out, key=lambda x: (-x.score, x.session.audit_id))


def _decision(event: RuntimeEvent, candidates: list[ScoredCandidate], cfg: dict, method: str, abstain: bool) -> AttributionResult:
    if not candidates:
        return AttributionResult(event.exec_id, method, None, None, None, None, None, True, "no-compatible-session", 0, root_exec_id=event.exec_id)
    best = candidates[0]
    second = candidates[1].score if len(candidates) > 1 else None
    margin = best.score - second if second is not None else best.score
    c = cfg["correlation"]
    reason = "selected-best-candidate"
    is_abstain = False
    if abstain and best.score < float(c["minimum_score"]):
        reason = "score-below-threshold"
        is_abstain = True
    elif abstain and len(candidates) > 1 and margin < float(c["minimum_margin"]):
        reason = "candidate-margin-too-small"
        is_abstain = True
    return AttributionResult(
        exec_id=event.exec_id,
        method=method,
        predicted_user=None if is_abstain else best.session.username,
        predicted_session=None if is_abstain else best.session.audit_id,
        score=best.score,
        second_score=second,
        margin=margin,
        abstained=is_abstain,
        reason=reason,
        candidate_count=len(candidates),
        root_exec_id=event.exec_id,
        evidence={"best_features": best.features, "best_audit_id": best.session.audit_id},
    )


def attribute_lineage(
    events: list[RuntimeEvent],
    sessions: list[AuditSession],
    cfg: dict,
    *,
    method: str = "kubetrace-id",
    abstain: bool = True,
) -> list[AttributionResult]:
    index = LineageIndex(events)
    roots = [index.by_id[r] for r in index.roots()]
    root_results: dict[str, AttributionResult] = {}
    for root in roots:
        root_results[root.exec_id] = _decision(root, score_candidates(root, sessions, cfg), cfg, method, abstain)

    out: list[AttributionResult] = []
    for event in events:
        root_id = index.root_id(event.exec_id)
        rr = root_results[root_id]
        if event.exec_id == root_id:
            out.append(rr)
            continue
        out.append(
            AttributionResult(
                exec_id=event.exec_id,
                method=method,
                predicted_user=rr.predicted_user,
                predicted_session=rr.predicted_session,
                score=rr.score,
                second_score=rr.second_score,
                margin=rr.margin,
                abstained=rr.abstained,
                reason="inherited-from-root:" + rr.reason,
                candidate_count=rr.candidate_count,
                root_exec_id=root_id,
                inherited=True,
                evidence={"root_exec_id": root_id},
            )
        )
    return out
