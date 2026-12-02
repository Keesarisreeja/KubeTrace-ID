from __future__ import annotations

import argparse
import json
from pathlib import Path

from kubetrace_id.analysis import summarize_trial_metrics
from kubetrace_id.pipeline import process_trial
from kubetrace_id.parsing.audit import parse_audit_sessions
from kubetrace_id.parsing.tetragon import parse_tetragon_events
from kubetrace_id.io import write_jsonl


def main(argv=None):
    p = argparse.ArgumentParser(prog="kubetrace-id")
    sub = p.add_subparsers(dest="cmd", required=True)

    a = sub.add_parser("parse-audit", help="Parse Kubernetes audit JSONL into exec sessions")
    a.add_argument("path")
    a.add_argument("--out", required=True)
    a.add_argument("--username-prefix", default="kt-")

    t = sub.add_parser("parse-tetragon", help="Parse Tetragon JSONL process_exec events")
    t.add_argument("path")
    t.add_argument("--out", required=True)
    t.add_argument("--namespace")
    t.add_argument("--pod")

    r = sub.add_parser("replay", help="Process a captured trial directory")
    r.add_argument("trial_dir")
    r.add_argument("--config", default="configs/default.yaml")

    an = sub.add_parser("analyze", help="Generate aggregate tables/plots from trial_metrics.csv")
    an.add_argument("metrics_csv")
    an.add_argument("--out", default="results/analysis")

    args = p.parse_args(argv)
    if args.cmd == "parse-audit":
        rows = parse_audit_sessions(args.path, args.username_prefix)
        write_jsonl(args.out, [x.to_dict() for x in rows])
        print(f"parsed {len(rows)} exec sessions")
    elif args.cmd == "parse-tetragon":
        rows = parse_tetragon_events(args.path, args.namespace, args.pod)
        write_jsonl(args.out, [x.to_dict() for x in rows])
        print(f"parsed {len(rows)} process_exec events")
    elif args.cmd == "replay":
        summary = process_trial(args.trial_dir, args.config)
        print(json.dumps(summary, indent=2))
    elif args.cmd == "analyze":
        summarize_trial_metrics(args.metrics_csv, args.out)
        print(f"analysis written to {args.out}")


if __name__ == "__main__":
    main()
