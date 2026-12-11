"""Freeze final central delivery progress before closeout."""
from quant_research.adapters.storage import write_json
from quant_research.continuity.session import task_progress
from study_v3 import REPORT,ledger

if __name__=='__main__':
    p=task_progress(ledger())
    assert p['ready'] and (p['N'],p['M'],p['R'])==(5,5,5)
    assert p['reference_matrix']['ready'] and p['reference_matrix']['completed']==1872
    assert p['reference_matrix']['reviewed']==1872 and not p['reference_matrix']['errors']
    assert not p['unbound_results']
    write_json(REPORT/'receipts/task-progress-final.json',p)
    print({k:p[k] for k in ('N','M','R','ready','unbound_results')},flush=True)
