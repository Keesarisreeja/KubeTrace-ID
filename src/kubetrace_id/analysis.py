from __future__ import annotations

from pathlib import Path
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from scipy.stats import wilcoxon


def _bootstrap_ci(values, n_boot=5000, seed=2026):
    x = pd.to_numeric(pd.Series(values), errors="coerce").dropna().to_numpy(float)
    if len(x) == 0:
        return float("nan"), float("nan"), float("nan")
    rng = np.random.default_rng(seed)
    means = rng.choice(x, size=(n_boot, len(x)), replace=True).mean(axis=1)
    return float(x.mean()), float(np.quantile(means, .025)), float(np.quantile(means, .975))


def _summary_ci(df: pd.DataFrame, metrics: list[str]) -> pd.DataFrame:
    rows=[]
    for method,g in df.groupby("method"):
        for metric in metrics:
            if metric not in g:
                continue
            mean,lo,hi=_bootstrap_ci(g[metric])
            rows.append({"method":method,"metric":metric,"n_trials":int(g[metric].notna().sum()),"mean":mean,"ci95_low":lo,"ci95_high":hi,"median":float(pd.to_numeric(g[metric],errors='coerce').median())})
    return pd.DataFrame(rows)


def _paired(df: pd.DataFrame, metric: str, reference: str="kubetrace-id") -> pd.DataFrame:
    if metric not in df:
        return pd.DataFrame()
    pivot=df.pivot_table(index="trial_id",columns="method",values=metric,aggfunc="mean")
    if reference not in pivot:
        return pd.DataFrame()
    rows=[]
    for method in pivot.columns:
        if method==reference:
            continue
        pair=pivot[[reference,method]].dropna()
        if pair.empty:
            continue
        diff=(pair[reference]-pair[method]).to_numpy(float)
        mean,lo,hi=_bootstrap_ci(diff)
        p=float("nan")
        nonzero=diff[np.abs(diff)>1e-12]
        if len(nonzero)>=2:
            try:
                p=float(wilcoxon(nonzero).pvalue)
            except ValueError:
                p=float("nan")
        rows.append({"metric":metric,"reference":reference,"comparison":method,"n_paired":len(diff),"mean_difference_ref_minus_comparison":mean,"ci95_low":lo,"ci95_high":hi,"wilcoxon_p":p})
    return pd.DataFrame(rows)


def summarize_trial_metrics(path: str | Path, out_dir: str | Path) -> None:
    path = Path(path)
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    df = pd.read_csv(path)
    if df.empty:
        raise ValueError("No trial metrics to analyse")
    metrics=[c for c in [
        "accuracy","wrong_assignment_rate","coverage","selective_error","macro_f1",
        "root_accuracy","root_wrong_assignment_rate","session_reconstruction_completeness","false_association_rate",
        "processing_ms","process_cpu_ms","rss_delta_mb"
    ] if c in df.columns]

    _summary_ci(df,metrics).to_csv(out/"method_summary_ci.csv",index=False)
    paired=pd.concat([_paired(df,m) for m in ["wrong_assignment_rate","coverage","root_wrong_assignment_rate","session_reconstruction_completeness","processing_ms"] if m in df],ignore_index=True)
    paired.to_csv(out/"paired_comparisons.csv",index=False)

    keys = [k for k in ["method", "concurrency", "overlap"] if k in df.columns]
    summary = df.groupby(keys, dropna=False)[metrics].agg(["count", "mean", "median", "std"]).reset_index()
    summary.to_csv(out / "stratified_summary.csv", index=False)

    if {"method", "wrong_assignment_rate", "coverage"}.issubset(df.columns):
        fig, ax = plt.subplots(figsize=(7.2, 4.8))
        for method, g in df.groupby("method"):
            ax.scatter(g["coverage"], g["wrong_assignment_rate"], label=method, alpha=.7)
        ax.set_xlabel("Attribution coverage")
        ax.set_ylabel("Wrong-assignment rate")
        ax.set_title("Risk–coverage behaviour")
        ax.legend(fontsize=8)
        fig.tight_layout()
        fig.savefig(out / "risk_coverage.png", dpi=180)
        plt.close(fig)

    if {"method", "concurrency", "wrong_assignment_rate"}.issubset(df.columns):
        agg = df.groupby(["method", "concurrency"])["wrong_assignment_rate"].mean().reset_index()
        fig, ax = plt.subplots(figsize=(7.2, 4.8))
        for method, g in agg.groupby("method"):
            ax.plot(g["concurrency"], g["wrong_assignment_rate"], marker="o", label=method)
        ax.set_xlabel("Concurrent exec sessions")
        ax.set_ylabel("Mean wrong-assignment rate")
        ax.set_title("Attribution error by concurrency")
        ax.legend(fontsize=8)
        fig.tight_layout()
        fig.savefig(out / "error_by_concurrency.png", dpi=180)
        plt.close(fig)

    if {"method", "overlap", "wrong_assignment_rate"}.issubset(df.columns):
        order=[x for x in ["none","low","medium","high"] if x in set(df["overlap"].dropna())]
        agg=df.groupby(["method","overlap"])["wrong_assignment_rate"].mean().reset_index()
        fig,ax=plt.subplots(figsize=(7.2,4.8))
        for method,g in agg.groupby("method"):
            g=g.set_index("overlap").reindex(order).dropna().reset_index()
            ax.plot(g["overlap"],g["wrong_assignment_rate"],marker="o",label=method)
        ax.set_xlabel("Session overlap")
        ax.set_ylabel("Mean wrong-assignment rate")
        ax.set_title("Attribution error by overlap")
        ax.legend(fontsize=8)
        fig.tight_layout()
        fig.savefig(out/"error_by_overlap.png",dpi=180)
        plt.close(fig)
