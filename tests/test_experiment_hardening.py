from pathlib import Path
import importlib.util

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("run_matrix", ROOT / "experiments" / "run_matrix.py")
run_matrix = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
SPEC.loader.exec_module(run_matrix)


def test_trial_seed_is_deterministic_and_condition_specific():
    a = run_matrix.deterministic_trial_seed(2026, "c2-high", 1)
    b = run_matrix.deterministic_trial_seed(2026, "c2-high", 1)
    c = run_matrix.deterministic_trial_seed(2026, "c2-high", 2)
    assert a == b
    assert a != c


def test_interactive_edge_scenarios_are_materially_different():
    standard = run_matrix._interactive_commands("KTGT_x_s1", "standard", .35)
    nested = run_matrix._interactive_commands("KTGT_x_s1", "nested-child", .35)
    background = run_matrix._interactive_commands("KTGT_x_s1", "background-child", .35)
    assert standard != nested
    assert standard != background
    assert any("sh -c" in x for x in nested)
    assert any("&" in x for x in background)
