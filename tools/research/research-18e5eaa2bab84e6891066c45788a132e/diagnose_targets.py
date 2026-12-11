"""Source-only diagnosis of frozen FIRE52 target preparation failure."""
from collections import Counter
import pandas as pd
from quant_research.adapters.storage import write_json
from study import adapter,OUT

a=adapter()
checks={}
actions=pd.DataFrame(a.market.actions).drop_duplicates('event_id')
for c in ('pay_date','share_available_date'):
    actions[c]=pd.to_datetime(actions[c],errors='coerce')
days=sorted(a.source_frame.loc[a.source_frame.formation_date.between(a.start,a.end),'formation_date'].unique())[::12]
checks['action_date_crossing']=[{'date':str(pd.Timestamp(d).date()),
    'cash_paid_share_pending':int((actions.cash_per_share.gt(0)&actions.pay_date.lt(d)&actions.share_available_date.ge(d)).sum()),
    'share_ready_cash_pending':int((actions.share_ratio.fillna(0).ne(0)&actions.share_available_date.lt(d)&actions.pay_date.ge(d)).sum())}
    for d in days]
for key in ('joint_loss_budget','bond_drawdown_state'):
    t,d=a.targets(key,1)
    states=a.state_receipts[f'{key}:candidate']
    checks[key]={'formation_dates':len(states),'reasons':dict(Counter(x.get('fallback','dynamic') for x in states)),
                 'states':states,'first_targets':t.head(12).to_dict('records')}
write_json(OUT/'target-diagnosis.json',checks)
print({k:{'reasons':v['reasons'],'first':v['states'][0]} for k,v in checks.items() if k!='action_date_crossing'})
print('action crossing',checks['action_date_crossing'])
