# Experiment protocol

## Expected behaviour

Simple time-based matching should become less reliable as concurrent sessions overlap. A session/lineage-aware method with explicit abstention should reduce wrong user assignments, but may reduce coverage.

## Independent variables

- concurrency: 1, 2, 3, 5 sessions;
- overlap: none/low/medium/high, controlled by session start gap;
- command mode: primary experiments use an interactive stdin shell (`kubectl exec -i ... -- sh`);
- edge controls: separate pod, direct command, nested child, benign runtime noise.

## Primary matrix

The default matrix contains 55 primary trials: 10 single-session trials plus 45 concurrency/overlap trials (2/3/5 users x 3 overlap levels x 5 repetitions). After the primary matrix is stable, run the separate edge matrix (25 trials): same-pod benign noise, direct-command mode, nested child processes, background child processes, and a simultaneous separate-pod control.

## Trial procedure

1. Confirm the cluster and target pod are healthy.
2. Start a fresh Tetragon log follower.
3. Record the current byte offset of the host-mounted API audit log.
4. Launch the scheduled synthetic user sessions.
5. Each session runs harmless commands and one `KTGT_<trial>_<session>` marker process.
6. Stop capture after a fixed grace period.
7. Copy only the newly written audit bytes into the trial directory.
8. Replay the captured evidence through all methods.
9. Build ground truth from marker descendants; exclude marker events from metrics.
10. Preserve raw evidence and processed outputs without manual editing.

## Pilot vs final evaluation

Pilot trials are used to validate timing and select defensible scoring/abstention settings. Use `experiments/tune_thresholds.py` only on pilot directories. Then copy the chosen values to `configs/locked_final.yaml`, record the rationale, and do not alter them after inspecting final-test performance.

## Methods compared

- B1: nearest audit start timestamp;
- B2: same pod/container + estimated session window;
- B3: KubeTrace session/lineage/lifetime score, forced to always choose the best candidate;
- Proposed: same richer evidence with minimum score and ambiguity-margin abstention.

This isolates the value of richer evidence from the separate value of refusing uncertain assignments.


## Reproducibility and anti-bias controls

- User ordering is deterministically shuffled per condition/repetition with a frozen base seed (2026), reducing confounding from always assigning the same identity to the earliest session.
- Every trial records the analysis configuration SHA-256 and raw evidence SHA-256 values.
- Final-phase collection requires `configs/locked_final.yaml`; the runner refuses to use the tunable default configuration for final trials.
- Final and edge phases are labelled in each manifest so pilot data can be excluded from confirmatory analysis.
