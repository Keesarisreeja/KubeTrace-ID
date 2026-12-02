# Analysis and interpretation guide

Interpret the implementation from repeated-trial evidence rather than a single run or screenshot.

## Primary metrics

- **accuracy**: correct assigned events divided by all eligible events; abstentions therefore reduce raw accuracy unless coverage is considered;
- **wrong-assignment rate**: incorrect user assignments / eligible events; this represents direct forensic harm;
- **coverage**: proportion of events for which the method made an identity decision;
- **selective error**: wrong assignments / non-abstained assignments;
- **macro-F1**: class-balanced identity F1 among assigned events;
- **processing time / CPU / RSS / events per second**: implementation cost and processing throughput of each attribution method.

Always report wrong-assignment rate and coverage together. A method can trivially reach zero wrong assignments by abstaining on everything.

## Required stratification

At minimum report metrics by:

- method;
- concurrency level;
- overlap class.

Aggregate numbers alone can hide the exact condition the research is designed to expose.

## Expected figure set

1. wrong-assignment rate vs concurrency;
2. coverage vs wrong-assignment / selective error (risk-coverage curve);
3. method performance by overlap class;
4. processing latency distribution;
5. a small number of evidence timelines showing correct, incorrect and abstained cases.

## Negative result

If KubeTrace-ID does not outperform time-based methods in a condition, report that result directly. Highly overlapping sessions may contain insufficient discriminative evidence for reliable identity attribution.


## Dataset hygiene

Analyse `phase=final` as the primary confirmatory dataset and `phase=edge` separately as robustness/control evidence. Do not pool `phase=pilot` into confirmatory results.
