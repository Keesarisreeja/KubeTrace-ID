from pathlib import Path
from kubetrace_id.lineage import LineageIndex
from kubetrace_id.parsing.tetragon import parse_tetragon_events
ROOT=Path(__file__).resolve().parents[1]

def test_lineage_root_and_descendants():
    ev=parse_tetragon_events(ROOT/'data/fixtures/single_trial/tetragon.jsonl')
    idx=LineageIndex(ev)
    assert idx.root_id('id-a')=='root-a'
    assert set(idx.descendants('root-a'))=={'mark-a','id-a','ls-a'}
    assert idx.roots()==['root-a']
