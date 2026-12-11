"""Audit FIRE52-02 candidate/control native paths before the first complete risk window."""
import pandas as pd
from quant_research.adapters.storage import RunStore, read_json, write_json
from study_v3 import OUT, BONDS

item='FIRE52-02'
result=read_json(OUT/'campaign/bank_fire_cashflow/items'/item/'result.json')
cache=RunStore(OUT/'campaign/_accounts')
books={role:cache.load_account(result['accounts'][role]['account_id'],result['accounts'][role]['identity'],required=True)[0]
       for role in ('candidate','control')}
start=pd.Timestamp('2022-12-29')
c=books['candidate']['daily_equity'].set_index('trade_date').sort_index()
b=books['control']['daily_equity'].set_index('trade_date').sort_index()
assert c.index.equals(b.index)
before=c.index[c.index<start]
navdiff=c.nav_cny-b.nav_cny
ret_diff=c.daily_return-b.daily_return
first=navdiff[navdiff.abs()>1e-8]
target={role:books[role]['frozen_targets'].query('formation_date < @start').pivot(index='formation_date',columns='ts_code',values='target_weight').fillna(0.)
        for role in books}
target_diff=target['candidate'].sub(target['control'],fill_value=0.)
orders={role:books[role]['orders'] for role in books}
ord_counts={role:int(len(o[pd.to_datetime(o.trade_date).lt(start)&o.fill_quantity.ne(0)])) for role,o in orders.items()}
peak={role:books[role]['daily_equity'].set_index('trade_date').nav_cny for role in books}
dd={role:ser/ser.cummax()-1 for role,ser in peak.items()}
proof={
 'candidate_account_id':result['accounts']['candidate']['account_id'],
 'control_account_id':result['accounts']['control']['account_id'],
 'first_risk_rule_formation':str(start.date()),
 'pre_rule_sessions':len(before),
 'pre_rule_target_max_abs_difference':float(target_diff.abs().max().max()),
 'pre_rule_nav_max_abs_difference_cny':float(navdiff.loc[before].abs().max()),
 'pre_rule_return_max_abs_difference':float(ret_diff.loc[before].abs().max()),
 'first_full_path_nav_difference':str(first.index[0].date()) if len(first) else None,
 'first_full_path_nav_difference_cny':float(first.iloc[0]) if len(first) else 0.,
 'pre_rule_fill_counts':ord_counts,
 'drawdown_troughs':{role:{'date':str(series.idxmin().date()),'max_drawdown':float(series.min())} for role,series in dd.items()},
 'trough_2022_04_26':{role:{'nav_cny':float(c.loc['2022-04-26','nav_cny'] if role=='candidate' else b.loc['2022-04-26','nav_cny']),
                             'drawdown':float(dd[role].loc['2022-04-26'])} for role in books},
 'note':'Pre-rule equality or difference is descriptive; early-path returns cannot be credited to a later first complete joint-loss observation.'}
write_json(OUT/'analysis'/item/'prerule-path-audit.json',proof)
print(proof)
