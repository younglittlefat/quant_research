"""Exact source-backed table for the AER236 final human report."""
from pathlib import Path
import json
import sys
ROOT=Path.cwd().resolve();RUN='research-f639779ade4b4ff2b87f42f33ff0b9b3'
ART=ROOT/'artifacts/research-sessions'/RUN;REPORT=ROOT/'reports'/RUN
sys.path.insert(0,str(ROOT/'tools'))
from quant_research.adapters.storage import read_json,write_json
from quant_research.continuity import session
rows=[]
for i in range(1,6):
    item='AER236-%02d'%i
    out=ART/'candidates'/item/'evaluation'
    review=read_json(out/'development-review.json')
    result=read_json(out/'result.json')
    roles=review['roles']
    gates=result['gates']
    row={'item':item,'trial_id':result['trial_id'],'status':result['status'],
        'candidate_returns':{s:roles['information:'+s]['metrics']['annual_return'] for s in ('normal','cost','delay')},
        'matched_returns':{s:roles['matched:'+s]['metrics']['annual_return'] for s in ('normal','cost','delay')},
        'base_returns':{s:roles['deployed:'+s]['metrics']['annual_return'] for s in ('normal','cost','delay')},
        'candidate_normal_vol':roles['information:normal']['metrics']['annual_volatility'],
        'candidate_normal_mdd':roles['information:normal']['metrics']['max_drawdown'],
        'matched_normal_vol':roles['matched:normal']['metrics']['annual_volatility'],
        'matched_normal_mdd':roles['matched:normal']['metrics']['max_drawdown'],
        'normal_cash':{r:roles[r+':normal']['mean_cash_weight'] for r in ('information','matched','deployed')},
        'normal_fees':{r:roles[r+':normal']['fees_cny'] for r in ('information','matched','deployed')},
        'target_events':result['target_activity']['matched']['interventions'],
        'effective_events':{k:g['evidence']['effective_interventions'] for k,g in gates.items()},
        'active_days':{k:g['evidence']['active_days'] for k,g in gates.items()},
        'power_for_1pp':{k:g['evidence']['power_planning']['power_for_1pp'] for k,g in gates.items()},
        'comparison_ref':session.reference(out/'comparisons.json'),
        'review_ref':session.reference(REPORT/'candidates'/item/'review.md')}
    rows.append(row)
extras={}
for i in (1,2):
    item='AER236-%02d'%i
    out=ART/'strong-controls'/item/'native-evaluation'
    data=read_json(out/'result.json')
    extras[item]={'static_code':data['static_code'],
        'static_returns':{s:data['metrics']['matched:'+s]['annual_return'] for s in ('normal','cost','delay')},
        'candidate_gaps':{s:data['comparisons']['matched:'+s]['annual_return_gap'] for s in ('normal','cost','delay')},
        'result_ref':session.reference(out/'result.json'),
        'review_ref':session.reference(REPORT/'strong-controls'/item/'review.md')}
write_json(REPORT/'receipts'/'summary-data.json',{'formal':rows,'strong_references':extras,
    'recovery_ref':session.reference(ART/'strong-controls'/'registration-rejection'/'recovery-receipt.json')})
print(json.dumps({'items':len(rows),'static':len(extras)},ensure_ascii=False))