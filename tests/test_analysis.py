from pathlib import Path
import pandas as pd
from kubetrace_id.analysis import summarize_trial_metrics


def test_analysis_writes_tables_and_figures(tmp_path):
    rows=[]
    for i in range(4):
        for method in ['baseline-nearest-time','kubetrace-id']:
            rows.append({
                'trial_id':f't{i}','condition':'c2-high','concurrency':2,'overlap':'high','method':method,
                'accuracy':0.8 if method=='kubetrace-id' else 0.6,
                'wrong_assignment_rate':0.05 if method=='kubetrace-id' else 0.25,
                'coverage':0.7 if method=='kubetrace-id' else 1.0,
                'selective_error':0.07 if method=='kubetrace-id' else 0.25,
                'macro_f1':0.8 if method=='kubetrace-id' else 0.6,
                'root_accuracy':0.8 if method=='kubetrace-id' else 0.6,
                'root_wrong_assignment_rate':0.05 if method=='kubetrace-id' else 0.25,
                'session_reconstruction_completeness':0.8 if method=='kubetrace-id' else 0.6,
                'processing_ms':1.2 if method=='kubetrace-id' else .5,
                'process_cpu_ms':1.0,
                'rss_delta_mb':.1,
            })
    csv=tmp_path/'m.csv';pd.DataFrame(rows).to_csv(csv,index=False)
    out=tmp_path/'out'
    summarize_trial_metrics(csv,out)
    assert (out/'method_summary_ci.csv').exists()
    assert (out/'paired_comparisons.csv').exists()
    assert (out/'risk_coverage.png').exists()
    assert (out/'error_by_concurrency.png').exists()
    assert (out/'error_by_overlap.png').exists()
