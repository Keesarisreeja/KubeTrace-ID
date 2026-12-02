# Test and generated data

KubeTrace-ID requires aligned control-plane identity, runtime process lineage and known session ground truth. The live experiment harness therefore generates its own controlled run data.

## Included fixtures

`data/fixtures/` contains small synthetic JSONL examples used by parser, correlation and regression tests. They are deterministic software-verification fixtures, not live experiment output.

## Generated run structure

Each live run can create:

- `manifest.json` — condition, synthetic users, session IDs and timing;
- `audit.jsonl` — Kubernetes audit records captured for the run;
- `tetragon.jsonl` — Tetragon runtime events captured for the run;
- `processed/ground_truth.jsonl` — process-to-session/user labels derived from instrumentation markers;
- method prediction files;
- `processed/summary.json` — run metrics.

Ground-truth marker processes (`KTGT_*`) are excluded from evaluation metrics and are never used as attribution features.

Generated run data is excluded from Git by default.
