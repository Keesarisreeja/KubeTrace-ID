from pathlib import Path
from kubetrace_id.cli import main
ROOT=Path(__file__).resolve().parents[1]

def test_cli_parse_audit(tmp_path,capsys):
    out=tmp_path/'audit.jsonl'
    main(['parse-audit',str(ROOT/'data/fixtures/single_trial/audit.jsonl'),'--out',str(out)])
    assert out.exists()
    assert 'parsed 1 exec sessions' in capsys.readouterr().out

def test_cli_parse_tetragon(tmp_path,capsys):
    out=tmp_path/'t.jsonl'
    main(['parse-tetragon',str(ROOT/'data/fixtures/single_trial/tetragon.jsonl'),'--out',str(out),'--namespace','kubetrace-lab','--pod','kubetrace-target'])
    assert out.exists()
    assert 'parsed 4 process_exec events' in capsys.readouterr().out
