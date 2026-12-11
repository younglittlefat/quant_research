from pathlib import Path
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity import session
from quant_research.continuity.delivery import inspect_comparison
from quant_research.adapters.storage import write_json
ROOT=Path.cwd(); RUN='research-3ca2a28961a14363ab020bab0fbc892d'
l=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT)
b,_,_=session.load_session(l)
s=next(x for x in b['comparisons'] if x['trial_id']=='AER226-BOND_EQUITY_RISK_SHARE-FIXED_BOND-DEVELOPMENT')
o,valid,_=inspect_comparison(s,b,l.status()['state'],ROOT)
p=ROOT/'artifacts/research-sessions'/RUN/'candidates/AER226-06'/'partial-observed.json'
write_json(p,{'observed':o,'valid':valid})
print({'backtested':o['backtested'],'complete':o['complete'],'valid':valid,'missing':o['missing_roles'],'errors':o['errors'],'comparisons':list(o['comparisons']),'roles':list(o['account_summary']['roles'])})
for k,v in o['account_summary']['roles'].items():
 print(k, {z:v.get(z) for z in ['mean_cash_weight','native_flow_totals']},v.get('periods',{}).get('full_cohort',{}).get('largest_absolute_contribution_share'))
