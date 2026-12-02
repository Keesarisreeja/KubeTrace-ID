from __future__ import annotations

from pathlib import Path
from typing import Any
import yaml

DEFAULT = {
    "namespace": "kubetrace-lab",
    "pod": "kubetrace-target",
    "container": "target",
    "correlation": {
        "time_scale_seconds": 1.5,
        "duration_scale_seconds": 1.5,
        "window_grace_seconds": 0.75,
        "max_open_session_seconds": 30.0,
        "weights": {"time": 0.30, "command": 0.20, "window": 0.15, "metadata": 0.05, "duration": 0.30},
        "minimum_score": 0.55,
        "minimum_margin": 0.12,
    },
}


def load_config(path: str | Path | None = None) -> dict[str, Any]:
    cfg = DEFAULT.copy()
    cfg["correlation"] = DEFAULT["correlation"].copy()
    cfg["correlation"]["weights"] = DEFAULT["correlation"]["weights"].copy()
    if path:
        with Path(path).open("r", encoding="utf-8") as fh:
            user = yaml.safe_load(fh) or {}
        for k, v in user.items():
            if k == "correlation" and isinstance(v, dict):
                for ck, cv in v.items():
                    if ck == "weights" and isinstance(cv, dict):
                        cfg["correlation"]["weights"].update(cv)
                    else:
                        cfg["correlation"][ck] = cv
            else:
                cfg[k] = v
    return cfg
