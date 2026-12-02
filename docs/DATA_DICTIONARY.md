# Data dictionary

## Audit session

| Field | Meaning |
|---|---|
| `audit_id` | Kubernetes API audit request UUID |
| `username` | Authenticated Kubernetes username |
| `groups` | Kubernetes groups from audit user info |
| `namespace`, `pod`, `container` | Target workload |
| `command` | Initial exec command parsed from request URI |
| `tty`, `stdin` | Exec request flags where present |
| `start_ts` | Earliest request-received timestamp |
| `end_ts` | ResponseComplete stage timestamp when available |
| `source_ip` | First audit source IP |

## Runtime event

| Field | Meaning |
|---|---|
| `exec_id` | Tetragon process execution identifier |
| `parent_exec_id` | Tetragon parent process execution identifier |
| `timestamp` | Process execution/start time |
| `end_timestamp` | Matching `process_exit` time when observed |
| `namespace`, `pod`, `container` | Kubernetes workload context |
| `binary`, `arguments` | Executed binary and arguments |
| `uid`, `pid` | Runtime Linux metadata when present |

## Ground truth

`GroundTruth` maps each captured process event under an instrumented exec root to the known trial/user/session. Marker events are tagged `marker=true` and excluded from performance metrics.

## Prediction

Every prediction preserves score, second-best score, margin, candidate count, abstention state/reason and whether the identity was inherited from a root process. This creates an auditable evidence trail rather than a black-box label.
