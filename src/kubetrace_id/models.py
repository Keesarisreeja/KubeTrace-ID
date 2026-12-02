from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from typing import Any


def parse_dt(value: str | datetime | None) -> datetime | None:
    if value is None or value == "":
        return None
    if isinstance(value, datetime):
        dt = value
    else:
        text = str(value).strip().replace("Z", "+00:00")
        dt = datetime.fromisoformat(text)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def iso(dt: datetime | None) -> str | None:
    if dt is None:
        return None
    return dt.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


@dataclass(slots=True)
class AuditSession:
    audit_id: str
    username: str
    groups: list[str]
    namespace: str
    pod: str
    container: str | None
    command: list[str]
    tty: bool | None
    stdin: bool | None
    start_ts: datetime
    end_ts: datetime | None = None
    source_ip: str | None = None
    response_code: int | None = None
    stages: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        d["start_ts"] = iso(self.start_ts)
        d["end_ts"] = iso(self.end_ts)
        return d


@dataclass(slots=True)
class RuntimeEvent:
    exec_id: str
    parent_exec_id: str | None
    timestamp: datetime
    end_timestamp: datetime | None
    namespace: str
    pod: str
    container: str | None
    binary: str
    arguments: str
    uid: int | None = None
    pid: int | None = None
    node_name: str | None = None
    event_type: str = "process_exec"

    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        d["timestamp"] = iso(self.timestamp)
        d["end_timestamp"] = iso(self.end_timestamp)
        return d


@dataclass(slots=True)
class AttributionResult:
    exec_id: str
    method: str
    predicted_user: str | None
    predicted_session: str | None
    score: float | None
    second_score: float | None
    margin: float | None
    abstained: bool
    reason: str
    candidate_count: int
    root_exec_id: str | None = None
    inherited: bool = False
    evidence: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(slots=True)
class GroundTruth:
    exec_id: str
    trial_id: str
    session_id: str
    username: str
    root_exec_id: str
    marker: bool = False
    negative: bool = False

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)
