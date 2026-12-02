from __future__ import annotations

import re
from dataclasses import dataclass

from kubetrace_id.lineage import LineageIndex
from kubetrace_id.models import GroundTruth, RuntimeEvent

MARKER_RE = re.compile(r"KTGT_([A-Za-z0-9_.-]+)_([A-Za-z0-9_.-]+)")
NOISE_RE = re.compile(r"KTNOISE_([A-Za-z0-9_.-]+)_([A-Za-z0-9_.-]+)")


@dataclass(slots=True)
class MarkerResolution:
    trial_id: str
    session_id: str
    marker_exec_id: str
    root_exec_id: str


def resolve_markers(events: list[RuntimeEvent], session_users: dict[str, str]) -> tuple[list[GroundTruth], list[MarkerResolution]]:
    idx = LineageIndex(events)
    # root -> (trial_id, session_id, username, negative)
    root_to_session: dict[str, tuple[str, str, str, bool]] = {}
    resolutions: list[MarkerResolution] = []
    marker_ids: set[str] = set()
    for e in events:
        text = f"{e.binary} {e.arguments}"
        match = MARKER_RE.search(text)
        negative = False
        username = None
        if match:
            trial_id, session_id = match.groups()
            if session_id not in session_users:
                continue
            username = session_users[session_id]
        else:
            noise = NOISE_RE.search(text)
            if not noise:
                continue
            trial_id, session_id = noise.groups()
            username = "__NO_USER__"
            negative = True
        root = idx.root_id(e.exec_id)
        root_to_session[root] = (trial_id, session_id, username, negative)
        marker_ids.add(e.exec_id)
        resolutions.append(MarkerResolution(trial_id, session_id, e.exec_id, root))

    truth: list[GroundTruth] = []
    for e in events:
        root = idx.root_id(e.exec_id)
        if root not in root_to_session:
            continue
        trial_id, session_id, user, negative = root_to_session[root]
        truth.append(GroundTruth(e.exec_id, trial_id, session_id, user, root, marker=e.exec_id in marker_ids, negative=negative))
    return truth, resolutions

