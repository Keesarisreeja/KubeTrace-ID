from __future__ import annotations

from collections import Counter
from typing import Iterable
import numpy as np
import pandas as pd
from sklearn.metrics import f1_score

from kubetrace_id.models import AttributionResult, GroundTruth


def join_predictions(predictions: Iterable[AttributionResult], truth: Iterable[GroundTruth]) -> pd.DataFrame:
    p = pd.DataFrame([x.to_dict() for x in predictions])
    t = pd.DataFrame([x.to_dict() for x in truth])
    if p.empty or t.empty:
        return pd.DataFrame()
    return t.merge(p, on="exec_id", how="inner")


def metrics(predictions: Iterable[AttributionResult], truth: Iterable[GroundTruth], *, exclude_markers: bool = True) -> dict[str, float | int]:
    df = join_predictions(predictions, truth)
    if df.empty:
        return {"n": 0, "accuracy": float("nan"), "wrong_assignment_rate": float("nan"), "coverage": float("nan"), "selective_error": float("nan"), "macro_f1": float("nan")}
    if exclude_markers:
        df = df[~df["marker"].astype(bool)]
    n = len(df)
    if n == 0:
        return {"n": 0, "accuracy": float("nan"), "wrong_assignment_rate": float("nan"), "coverage": float("nan"), "selective_error": float("nan"), "macro_f1": float("nan")}
    assigned = ~df["abstained"].astype(bool)
    negative = df["negative"].astype(bool) if "negative" in df.columns else pd.Series(False, index=df.index)
    # For positive cases, a correct decision is the correct assigned user.
    # For negative/no-user controls, the correct decision is to abstain.
    correct = ((~negative) & assigned & (df["predicted_user"] == df["username"])) | (negative & ~assigned)
    wrong = ((~negative) & assigned & (df["predicted_user"] != df["username"])) | (negative & assigned)
    coverage = float(assigned.mean())
    selective_error = float(wrong.sum() / max(assigned.sum(), 1))
    false_association_rate = float((negative & assigned).sum() / max(int(negative.sum()), 1)) if negative.any() else float("nan")
    is_root = df["exec_id"] == df["root_exec_id_x"] if "root_exec_id_x" in df.columns else pd.Series(False, index=df.index)
    root_n = int(is_root.sum())
    root_correct = int((correct & is_root).sum())
    root_wrong = int((wrong & is_root).sum())
    pos = ~negative
    per_session = pd.DataFrame({"session_id": df.loc[pos, "session_id"], "correct": correct.loc[pos].astype(float)}).groupby("session_id")["correct"].mean()
    session_completeness = float(per_session.mean()) if len(per_session) else float("nan")
    # Macro F1 is computed on assigned items only; coverage is always reported alongside it.
    mf1 = float("nan")
    positive_assigned = assigned & ~negative
    if positive_assigned.any():
        mf1 = float(f1_score(df.loc[positive_assigned, "username"], df.loc[positive_assigned, "predicted_user"], average="macro", zero_division=0))
    return {
        "n": int(n),
        "correct": int(correct.sum()),
        "wrong": int(wrong.sum()),
        "abstained": int((~assigned).sum()),
        "accuracy": float(correct.mean()),
        "wrong_assignment_rate": float(wrong.mean()),
        "coverage": coverage,
        "selective_error": selective_error,
        "macro_f1": mf1,
        "negative_n": int(negative.sum()),
        "false_association_rate": false_association_rate,
        "root_n": root_n,
        "root_accuracy": float(root_correct / root_n) if root_n else float("nan"),
        "root_wrong_assignment_rate": float(root_wrong / root_n) if root_n else float("nan"),
        "session_reconstruction_completeness": session_completeness,
    }


def bootstrap_metric(df: pd.DataFrame, value_col: str, n_boot: int = 2000, seed: int = 2026) -> tuple[float, float, float]:
    vals = pd.to_numeric(df[value_col], errors="coerce").dropna().to_numpy(float)
    if len(vals) == 0:
        return float("nan"), float("nan"), float("nan")
    rng = np.random.default_rng(seed)
    samples = rng.choice(vals, size=(n_boot, len(vals)), replace=True).mean(axis=1)
    return float(vals.mean()), float(np.quantile(samples, .025)), float(np.quantile(samples, .975))


def confusion_counts(predictions: Iterable[AttributionResult], truth: Iterable[GroundTruth]) -> dict[str, int]:
    df = join_predictions(predictions, truth)
    if df.empty:
        return {}
    pairs = Counter(zip(df["username"], df["predicted_user"].fillna("ABSTAIN")))
    return {f"{a}->{b}": int(n) for (a,b),n in sorted(pairs.items())}
