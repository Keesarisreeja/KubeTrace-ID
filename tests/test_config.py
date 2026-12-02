from pathlib import Path
from kubetrace_id.config import load_config
ROOT=Path(__file__).resolve().parents[1]
def test_config_loads_weights():
    c=load_config(ROOT/'configs/default.yaml')
    assert abs(sum(c['correlation']['weights'].values())-1.0)<1e-9
