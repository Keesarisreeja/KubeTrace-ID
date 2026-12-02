from pathlib import Path
from kubetrace_id.config import load_config
from kubetrace_id.correlation import attribute_lineage
from kubetrace_id.parsing.audit import parse_audit_sessions
from kubetrace_id.parsing.tetragon import parse_tetragon_events
ROOT=Path(__file__).resolve().parents[1]
CFG=load_config(ROOT/'configs/default.yaml')

def test_single_user_attributed():
    d=ROOT/'data/fixtures/single_trial'
    s=parse_audit_sessions(d/'audit.jsonl');e=parse_tetragon_events(d/'tetragon.jsonl')
    p=attribute_lineage(e,s,CFG)
    root=next(x for x in p if x.exec_id=='root-a')
    assert not root.abstained
    assert root.predicted_user=='kt-alice'
    assert all(x.predicted_user=='kt-alice' for x in p)

def test_high_overlap_can_abstain():
    d=ROOT/'data/fixtures/ambiguous_trial'
    s=parse_audit_sessions(d/'audit.jsonl');e=parse_tetragon_events(d/'tetragon.jsonl')
    p=attribute_lineage(e,s,CFG)
    roots=[x for x in p if x.exec_id in {'root-a','root-b'}]
    assert any(x.abstained for x in roots)

def test_forced_variant_never_abstains_when_candidates_exist():
    d=ROOT/'data/fixtures/ambiguous_trial'
    s=parse_audit_sessions(d/'audit.jsonl');e=parse_tetragon_events(d/'tetragon.jsonl')
    p=attribute_lineage(e,s,CFG,method='forced',abstain=False)
    assert not any(x.abstained for x in p)


def test_abstention_can_avoid_misleading_time_assignment():
    from kubetrace_id.baselines import nearest_timestamp
    from kubetrace_id.ground_truth import resolve_markers
    from kubetrace_id.evaluation import metrics
    d=ROOT/'data/fixtures/misleading_time_trial'
    s=parse_audit_sessions(d/'audit.jsonl');e=parse_tetragon_events(d/'tetragon.jsonl')
    truth,_=resolve_markers(e,{'s1':'kt-alice','s2':'kt-bob'})
    b=metrics(nearest_timestamp(e,s),truth)
    k=metrics(attribute_lineage(e,s,CFG),truth)
    assert b['wrong_assignment_rate']>0
    assert k['wrong_assignment_rate']<=b['wrong_assignment_rate']


def test_duration_evidence_can_correct_misleading_start_time():
    from kubetrace_id.baselines import nearest_timestamp
    from kubetrace_id.ground_truth import resolve_markers
    from kubetrace_id.evaluation import metrics
    d=ROOT/'data/fixtures/duration_disambiguation_trial'
    s=parse_audit_sessions(d/'audit.jsonl');e=parse_tetragon_events(d/'tetragon.jsonl')
    truth,_=resolve_markers(e,{'s1':'kt-alice','s2':'kt-bob'})
    b=metrics(nearest_timestamp(e,s),truth)
    k=metrics(attribute_lineage(e,s,CFG),truth)
    assert b['wrong_assignment_rate']>0
    assert k['wrong_assignment_rate']<b['wrong_assignment_rate']
    assert k['coverage']>0
