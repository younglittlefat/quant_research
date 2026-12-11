"""Reflect registered zero-account trial that never reached comparison registration."""
from pathlib import Path
import json,sys
ROOT=Path.cwd().resolve();RUN='research-1583e8987c014d4fa4baabee11314095'
ART=ROOT/'artifacts/research-sessions'/RUN;REPORT=ROOT/'reports'/RUN/'candidates/AER235-02-R1'
CODE=ROOT/'tools/research'/RUN;TID='AER235-DURATION_COST_HURDLE-DEVELOPMENT-REPAIR1'
sys.path.insert(0,str(ROOT/'tools'))
from quant_research.adapters.storage import read_json,write_json
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity import session
l=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT);t=l.status()['state']['trials'][TID]
assert t['status']=='blocked' and t['reflection']['pending']
a=read_json(REPORT/'analysis-zero-account-failure.json')
summary={'ref':session.reference(REPORT/'review-zero-account-failure.md'),'scope':'Zero new accounts; failure before comparison registration.'}
l.reflect({'trial_id':TID,'observed':a['controls_and_qualification'],'explanation':a['decision'],
 'next_action':'Register REPAIR2 with output directory creation, same economics and provider bytes.',
 'memory_application':'AER232-02 history and AER235-02 original four-account failed attempt remain; this zero-account engineering failure adds no economic evidence.',
 'failure_boundary':'Zero new accounts, zero registered comparison for this trial; no repaired strategy outcome or qualification.',
 'learning_refs':[summary['ref'],session.reference(CODE/'run_repair_02.py'),session.reference(ART/'repair-02-record.json')],
 'asset_attribution':summary,'regime_attribution':summary,'bad_windows':summary,'concentration':summary,
 'information_clock':'No execution; original frozen T-close and T+1/T+2 plan preserved.',
 'control_findings':summary})
p=session.task_progress(l);write_json(ART/'progress.json',p)
print(json.dumps({k:p[k] for k in ('N','M','R','ready')},ensure_ascii=False))
