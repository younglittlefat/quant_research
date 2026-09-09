import importlib.util
from pathlib import Path

path=Path(__file__).resolve().parents[1]/'tools/check_research_memory.py'
spec=importlib.util.spec_from_file_location('research_memory_guard',path)
module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)


def test_renaming_output_does_not_reopen_a_closed_formula():
    index={'decisions':[{'formula_key':'lane:mechanism:v1','decision':'close_exact_design','failure_reasons':['cost'],'reopen_rule':'new evidence required'}]}
    assert module.check(index,'lane:mechanism:v1')['status']=='blocked_exact_restart'
    assert module.check(index,'lane:mechanism:v2')['semantic_review_still_required']
