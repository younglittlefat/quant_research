"""Call the exact FIRE65 executable source pools without selecting targets."""
from pathlib import Path
import hashlib
import json
import importlib.util

import pandas as pd

from quant_research.lanes.adapters import Context
from quant_research.lanes.fire_complements import FIRERound6

ROOT = Path(__file__).resolve().parents[3]
RUN = 'research-38381bda386d486ba71bc6c91848bf38'
OUT = ROOT / 'artifacts/research-sessions' / RUN
POLICY_PATH = Path(__file__).with_name('policy_v3.py')
SPEC = importlib.util.spec_from_file_location('fire65_policy',POLICY_PATH)
policy = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(policy)

def _quarter_feasible(p):
    groups={q:set(p.loc[p[q].gt(0),'ts_code']) for q in ('q1','q4','q3','q2')}
    industry=p.set_index('ts_code').industry.to_dict()
    def search(order,chosen,counts):
        if not order:return True
        for code in sorted(groups[order[0]]):
            name=industry[code]
            if code in chosen or counts.get(name,0)>=2:continue
            next_counts=dict(counts);next_counts[name]=next_counts.get(name,0)+1
            if search(order[1:],chosen+(code,),next_counts):return True
        return False
    return search(('q1','q4','q3','q2'),(),{})

def audit():
    a=FIRERound6(Context(policy.f64.SNAPSHOTS,initial_cash=1e6))
    events=policy.actions(a.market)
    f=policy.source_frame(a,events)
    prices, sampled=policy.adjusted_prices(a)
    base,_=policy.stocks.targets(f,a.lane,'paid_price_common',direction=1,end=a.end)
    formations=pd.DatetimeIndex(sorted(base.formation_date.unique()))
    assert len(formations)==17
    rows=[]
    for day in formations:
        day=pd.Timestamp(day)
        for key in policy.KEYS:
            p=policy.pool(key,f,day,prices,sampled,a.market,events)
            assert p.ts_code.is_unique
            assert p[['candidate_raw','control_raw','parent_raw','extra_raw']].notna().all().all()
            capacity=int(p.groupby('industry').size().clip(upper=2).sum())
            assert capacity>=10
            row={'formation':str(day.date()),'key':key,'common_source_rows':len(p),
                 'industry_cap_capacity':capacity,'warmup':bool(p.warmup.iloc[0]),
                 'max_initial_board_lot_close_cost':float((p.close_price*100).max()),
                 'all_initial_lots_within_49000':bool((p.close_price*100<=49000).all())}
            assert row['all_initial_lots_within_49000']
            if key=='quarter_complement':
                row['positive_quarter_source_counts']={q:int(p[q].gt(0).sum()) for q in ('q1','q2','q3','q4')}
                row['four_distinct_quarter_slots_feasible']=_quarter_feasible(p)
                assert row['four_distinct_quarter_slots_feasible']
            if key=='net_liquidity_change':
                row['current_visible_max']=str(p.p_balance_available.max().date())
                row['prior_visible_max']=str(p.prior_p_balance_available.max().date())
                row['paired_fiscal_end_all']=bool(p.prior_p_balance_fiscal_end.eq(p.end_date-pd.DateOffset(years=1)).all())
                assert row['paired_fiscal_end_all']
            rows.append(row)
    by_key={k: {'min_source_rows':min(r['common_source_rows'] for r in rows if r['key']==k),
               'min_industry_capacity':min(r['industry_cap_capacity'] for r in rows if r['key']==k),
               'warmup_formations':[r['formation'] for r in rows if r['key']==k and r['warmup']]}
            for k in policy.KEYS}
    result={'schema':'fire65_executable_source_audit_v5','run_id':RUN,
            'policy_ref':{'path':str(POLICY_PATH),'sha256':hashlib.sha256(POLICY_PATH.read_bytes()).hexdigest()},
            'source_frame_sha256':policy.f64.FRAME_SHA,
            'source_actions_count':len(events),'formations':len(formations),
            'by_key':by_key,'rows':rows,
            'returns_observed':False,'targets_generated':False,
            'timing':'Formation day decision 23:59 Asia/Shanghai after observed same-day close; next session 09:30 execution. Same-day or historically undated share actions and initial board lots above CNY49000 are excluded from every role.',
            'bounds':'Source and common-control pool only; no candidate names, rank output, target interventions, fills, power, or account returns. Current vendor revision does not certify first PIT; initial lot proxy does not guarantee later cash-account fills.'}
    OUT.mkdir(parents=True,exist_ok=True)
    path=OUT/'source-audit-executable-v5.json'
    assert not path.exists()
    path.write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({'path':str(path),'by_key':by_key},ensure_ascii=False),flush=True)

if __name__=='__main__':
    audit()
