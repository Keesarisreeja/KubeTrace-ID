# Architecture

## Scope

KubeTrace-ID is not a general intrusion-detection system. Its job is narrower: join Kubernetes control-plane identity evidence to container runtime process evidence and quantify when that attribution is reliable.

```text
kubectl exec request
       |
       v
Kubernetes API audit JSON -------------------+
  auditID, username, pod, time, command       |
                                              v
                                      Canonical session model
                                              |
Tetragon process lifecycle JSON ------------------+
  exec_id, parent_exec_id, pod, binary, start/end time  |
                                              v
                                      Root-process candidates
                                              |
                            +-----------------+-----------------+
                            |                                   |
                    baseline matchers                  KubeTrace-ID score
                                                             |
                                                   margin / abstention
                                                             |
                                                  user OR uncertain
                                                             |
                                                     evaluation vs
                                                     controlled truth
```

## Why process lineage matters

The hard decision is assigning the *root* runtime process created by an exec session. Once a root shell/process has defensible identity evidence, Tetragon's `parent_exec_id` can propagate that session evidence to descendants. This prevents every child command from being independently re-guessed by timestamp.

## Why abstention matters

If two nearly simultaneous sessions target the same pod with the same initial shell, existing telemetry may be insufficient to distinguish them. The proposed method therefore uses both an absolute score threshold and a best-vs-second-best margin. When those conditions are not met, the correct output is `ABSTAIN`, not a fabricated identity.

## Current scoring model

The root-session score is intentionally interpretable:

`S = w_time*T + w_command*C + w_window*W + w_metadata*M + w_duration*D`

The duration term compares the runtime root-process exit time with the API session completion time when both are available; missing end evidence receives a neutral score. The tunable configuration is stored in `configs/default.yaml`; the frozen confirmatory configuration is stored in `configs/locked_final.yaml`.
