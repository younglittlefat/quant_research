"""Preserve full native order audit in artifacts and publish a compact, source-bound summary."""
from pathlib import Path
from collections import Counter
from quant_research.adapters.storage import read_json, write_json
from quant_research.continuity import session

ROOT=Path.cwd().resolve()
RUN='research-030dcc16d5c24af19113c098cff714ab'
ART=ROOT/'artifacts/research-sessions'/RUN/'candidates/AER238-01'
REPORT=ROOT/'reports'/RUN/'candidates/AER238-01'
source=REPORT/'sector-fill-audit.json'
full=ART/'sector-fill-audit-full.json'
assert source.is_file() and not full.exists()
source.rename(full)
data=read_json(full)
rows={}
for scenario,row in data['scenarios'].items():
    reasons=Counter(o['reason'] for item in row['missing_orders'] for o in item['orders'])
    rows[scenario]={
        'selected_signal_days':row['selected_signal_days'],
        'positive_holding_days':row['positive_holding_days'],
        'aligned_missing_days':row['aligned_missing_days'],
        'missing_dates':row['missing_dates'],
        'missing_order_reasons':dict(reasons),
        'missing_order_count':sum(reasons.values()),
    }
    assert rows[scenario]['aligned_missing_days']==12
    assert reasons==Counter({'policy_adjacent_reversal_cooldown':72})
write_json(REPORT/'sector-fill-summary.json',{
    'scenarios':rows,'full_ref':session.reference(full),
    'interpretation':'49 sector_equal T signals align to T+1/T+2; 37 dates show sector holdings. On the other 12 dates six sector buy requests each (72 per scenario) were rejected by the native policy_adjacent_reversal_cooldown. This is a recorded policy outcome, not a cash/lot inference; no new account was run.',
    'not_events':'Signal days, native buys, holding days and independent target-event/power counts remain distinct.'})
print({s:(v['selected_signal_days'],v['positive_holding_days'],v['missing_order_reasons']) for s,v in rows.items()})