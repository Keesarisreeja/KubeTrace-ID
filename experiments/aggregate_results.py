#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
from pathlib import Path
import pandas as pd


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("runs_dir")
    ap.add_argument("out_csv")
    args=ap.parse_args()
    rows=[]
    for trial in sorted(Path(args.runs_dir).iterdir()):
        if not trial.is_dir():
            continue
        mp=trial/"manifest.json"; sp=trial/"processed"/"summary.json"
        if not mp.exists() or not sp.exists():
            continue
        m=json.loads(mp.read_text()); s=json.loads(sp.read_text())
        for method,metrics in s["methods"].items():
            row={
                "trial_id":m["trial_id"], "phase":m.get("phase","unknown"), "condition":m["condition"], "concurrency":m["concurrency"],
                "overlap":m["overlap"], "command_mode":m.get("command_mode","unknown"), "scenario":m.get("scenario","standard"), "method":method,
            }
            row.update(metrics)
            rows.append(row)
    out=Path(args.out_csv);out.parent.mkdir(parents=True,exist_ok=True)
    pd.DataFrame(rows).to_csv(out,index=False)
    print(f"wrote {len(rows)} method-trial rows to {out}")

if __name__=="__main__": main()
