from pathlib import Path
from kubetrace_id.parsing.audit import parse_audit_sessions
from kubetrace_id.parsing.tetragon import parse_tetragon_events

ROOT=Path(__file__).resolve().parents[1]

def test_audit_parser_deduplicates_stages():
    s=parse_audit_sessions(ROOT/'data/fixtures/single_trial/audit.jsonl')
    assert len(s)==1
    assert s[0].username=='kt-alice'
    assert s[0].namespace=='kubetrace-lab'
    assert s[0].pod=='kubetrace-target'
    assert s[0].command==['sh']
    assert s[0].end_ts is not None
    assert set(s[0].stages)=={'RequestReceived','ResponseComplete'}

def test_tetragon_parser_process_fields():
    e=parse_tetragon_events(ROOT/'data/fixtures/single_trial/tetragon.jsonl','kubetrace-lab','kubetrace-target')
    assert len(e)==4
    assert e[1].parent_exec_id=='root-a'
    assert e[1].binary=='/bin/touch'
