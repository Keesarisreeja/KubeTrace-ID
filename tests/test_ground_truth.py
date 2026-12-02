from pathlib import Path
from kubetrace_id.ground_truth import resolve_markers
from kubetrace_id.parsing.tetragon import parse_tetragon_events
ROOT=Path(__file__).resolve().parents[1]

def test_marker_ground_truth_maps_tree():
    e=parse_tetragon_events(ROOT/'data/fixtures/ambiguous_trial/tetragon.jsonl')
    truth,res=resolve_markers(e,{'s1':'kt-alice','s2':'kt-bob'})
    by={x.exec_id:x for x in truth}
    assert by['root-a'].username=='kt-alice'
    assert by['id-a'].username=='kt-alice'
    assert by['root-b'].username=='kt-bob'
    assert by['ls-b'].username=='kt-bob'
    assert len(res)==2
