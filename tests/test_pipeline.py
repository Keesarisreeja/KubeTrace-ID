import json
from pathlib import Path
from kubetrace_id.pipeline import process_trial
ROOT=Path(__file__).resolve().parents[1]

def test_pipeline_single(tmp_path):
    src=ROOT/'data/fixtures/single_trial'
    import shutil
    dst=tmp_path/'trial';shutil.copytree(src,dst)
    out=process_trial(dst,ROOT/'configs/default.yaml')
    assert out['sessions_detected']==1
    assert out['truth_events']>=3
    assert out['methods']['kubetrace-id']['wrong']==0
    assert (dst/'processed/summary.json').exists()

def test_pipeline_ambiguous(tmp_path):
    src=ROOT/'data/fixtures/ambiguous_trial'
    import shutil
    dst=tmp_path/'trial';shutil.copytree(src,dst)
    out=process_trial(dst,ROOT/'configs/default.yaml')
    assert out['sessions_detected']==2
    assert out['truth_events']>=4
    assert out['methods']['kubetrace-id']['abstained']>=1
