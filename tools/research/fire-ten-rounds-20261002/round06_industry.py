"""Record the actual industry filter limitation without changing frozen accounts."""
from datetime import datetime, timezone
from pathlib import Path

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json, write_json
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity.session import reference

ROOT=Path(__file__).resolve().parents[3]
CHILD=Path('D:/git/quant-research-fire-ten-20261002-06')
RUN='research-7afc15b58d80462b8ad047f3257504db'
BATCH='fire-ten-rounds-20261002'
lane='bank_fire_cashflow'
out=ROOT/'reports'/BATCH/'receipts/round-06/financial-industry-check.json'
assert not out.exists()
ledger=MySQLResearchLedger(lane, workspace=ROOT)
state=ledger.status()['state']
mandate=ledger.mandate(state)
assert mandate['constraints']['assets'] == ['PIT沪深主板流通市值上70%', '511010.SH', '511260.SH']
assert mandate['execution']['initial_cash'] == 1000000
diagnostic=CHILD/'artifacts/research-sessions'/RUN/'analysis/FIRE74-03/source-diagnostic-financial.json'
observed=read_json(diagnostic)
assert {r['industry_name'] for r in observed['insurance_codes_in_actual_pool']} == {'非银金融'}
refs=[reference(Path(__file__)),reference(diagnostic),
      reference(ROOT/'reports'/BATCH/'round-06-financial-industry-note.md'),
      reference(CHILD/'reports'/RUN/'plan-v2.md'),
      reference(CHILD/'tools/research'/RUN/'sources.py')]
store=CentralStore()
session,revision=store.get('research_session',lane+'/'+RUN)
result={'status':'passed_with_classification_limitation','checked_at':datetime.now(timezone.utc).isoformat(),
        'run_id':RUN,'session_revision':revision,'actual_mandate_constraints':mandate['constraints'],
        'initial_cash':mandate['execution']['initial_cash'],
        'finding':'The frozen inherited nonfinancial flag and regex do not exclude the actual industry label 非银金融. Do not claim an exhaustively verified nonfinancial pool.',
        'action':'Keep frozen permissible accounts unchanged; disclose classification and financial-accounting comparability limitations. Check actual scope across 02-04 before final interpretation.',
        'classification_found_after_returns':True,'parent_backtests':0,'refs':refs}
result['archive']=store.archive_evidence(refs,ROOT)
store.resolve_many(r['sha256'] for r in refs)
result['NAS_readback']=True
write_json(out,result)
ref=reference(out)
store.archive_evidence([ref],ROOT)
store.resolve(ref['sha256'])
print('Actual central asset mandate and frozen industry-filter limitation archived; no account or pool changed.',flush=True)
