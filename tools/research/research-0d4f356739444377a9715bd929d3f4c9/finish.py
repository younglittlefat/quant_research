"""FIRE49 final central completion check."""
from pathlib import Path
from datetime import datetime,timezone
from collections import Counter
import argparse,json
from quant_research.adapters.storage import read_json,write_json,RunStore,file_hash
from quant_research.adapters.research_efficiency import summarize,export
from quant_research.continuity.session import reference,task_progress,load_session,task_logs,close_session
from quant_research.continuity.contracts import verify_ref
from study import ROOT,RUN,OUT,REPORT,ledger
ITEMS=[f'FIRE49-{n:02}' for n in range(1,6)]

def progress():
 p=task_progress(ledger());assert p['ready'] and p['reference_matrix_ready'] and (p['N'],p['M'],p['R'])==(5,5,5)
 assert len(p['candidates'])==5 and all(x['comparable'] and x['economic_review'] for x in p['candidates'])
 assert not p['unbound_results'] and p['reference_matrix']['completed']==p['reference_matrix']['reviewed']==1872
 write_json(REPORT/'receipts/task-progress-final.json',p);print({k:p[k] for k in ['N','M','R','ready']},flush=True)

if __name__ == "__main__":
 progress()
