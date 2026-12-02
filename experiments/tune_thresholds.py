#!/usr/bin/env python3
"""Pilot-only threshold sweep.

Use this on pilot trials only. Do not tune on final evaluation trials.
The script reports the risk/coverage trade-off for candidate minimum score and
minimum margin values; it does not silently overwrite the final configuration.
"""
from __future__ import annotations

import argparse
import copy
import json
from pathlib import Path
import pandas as pd

from kubetrace_id.config import load_config
from kubetrace_id.correlation import attribute_lineage
from kubetrace_id.evaluation import metrics
from kubetrace_id.ground_truth import resolve_markers
from kubetrace_id.parsing.audit import parse_audit_sessions
from kubetrace_id.parsing.tetragon import parse_tetragon_events


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('trial_dirs', nargs='+')
    ap.add_argument('--config', default='configs/default.yaml')
    ap.add_argument('--out', default='results/pilot/threshold_sweep.csv')
    args=ap.parse_args()
    base=load_config(args.config)
    rows=[]
    for min_score in [0.45,0.50,0.55,0.60,0.65,0.70]:
        for min_margin in [0.03,0.05,0.08,0.10,0.12,0.15,0.20,0.25]:
            pooled=[]
            for td in map(Path,args.trial_dirs):
                manifest=json.loads((td/'manifest.json').read_text())
                sessions=parse_audit_sessions(td/'audit.jsonl',manifest.get('username_prefix','kt-'))
                events=parse_tetragon_events(td/'tetragon.jsonl',manifest['namespace'],manifest['pod'])
                truth,_=resolve_markers(events,{s['session_id']:s['username'] for s in manifest['sessions']})
                cfg=copy.deepcopy(base)
                cfg['correlation']['minimum_score']=min_score
                cfg['correlation']['minimum_margin']=min_margin
                pred=attribute_lineage(events,sessions,cfg)
                pooled.append(metrics(pred,truth))
            df=pd.DataFrame(pooled)
            rows.append({
                'minimum_score':min_score,'minimum_margin':min_margin,'trials':len(df),
                'mean_wrong_assignment_rate':df['wrong_assignment_rate'].mean(),
                'mean_coverage':df['coverage'].mean(),
                'mean_selective_error':df['selective_error'].mean(),
                'mean_accuracy':df['accuracy'].mean(),
            })
    out=Path(args.out);out.parent.mkdir(parents=True,exist_ok=True)
    pd.DataFrame(rows).sort_values(['mean_wrong_assignment_rate','mean_coverage'],ascending=[True,False]).to_csv(out,index=False)
    print(out)

if __name__=='__main__': main()
