"""Retain failed strict-control audit and verify its target/holding continuity."""
from operations import *
from quant_research.adapters.storage import RunStore
import pandas as pd
folder=ART/'candidates/AER221-03/evaluation'; rows={}
for key,a in read_json(folder/'accounts.json').items():
 if not key.startswith('matched:'):continue
 t,_=RunStore(folder/'run').load_account(a['account_id'],required=True)
 f=t['frozen_targets']; f=f[pd.to_datetime(f.formation_date)>=pd.Timestamp('2021-09-30')]
 assert f['511260.SH'].gt(0).all()
 assert f.drop(columns=['formation_date','511260.SH']).abs().max().max()==0
 o=t['order_ledger'];new=o[pd.to_datetime(o.signal_date)>=pd.Timestamp('2021-09-30')]
 h=t['holding_ledger'];cal=pd.DatetimeIndex(t['daily_equity'].trade_date);first=cal[cal.get_loc(pd.Timestamp('2021-09-30'))+(2 if key.endswith(':delay') else 1)]
 h=h[(pd.to_datetime(h.trade_date)>=pd.Timestamp(first))&h.ts_code.eq('511260.SH')&h.shares.gt(0)]
 rows[key]={'new_rule_signal_count':len(f),'positive_treasury_targets':int(f['511260.SH'].gt(0).sum()),'target_min':float(f['511260.SH'].min()),'target_max':float(f['511260.SH'].max()),'other_targets_zero':True,'treasury_holding_days':int(h.trade_date.nunique()),'new_signal_buys':int((new.ts_code.eq('511260.SH')&new.filled_shares.gt(0)).sum()),'strict_frozen_new_buy_requirement_passed':False,'account_ref':ref(folder/'run/accounts'/a['account_id']/'manifest.json')}
write_json(REPORT/'candidates/AER221-03/audit-scope-note.json',{'original_audit_ref':ref(CODE/'audit.py'),'later_audit_ref':ref(CODE/'audit_v2.py'),'original_output_ref':ref(ART/'candidate03-audit.txt'),'later_output_ref':ref(REPORT/'candidates/AER221-03/mechanism-audit.json'),'stage':'after all nine returns, before economic review','error':'Original audit assertion failed on matched control requiring new-signal buy fills. audit_v2 separates candidate new-buy requirement and control holdings, but its implemented=true for matched rows is descriptive continuity ONLY, not passing the stricter frozen control new-buy evidence. Original plan remains unchanged.','strict_control_audit_passed':False,'candidate_two_bonds_passed':True,'rows':rows,'decision':'Keep all descriptive comparisons. Fixed control target continually holds 511260; no obsolete residual and no forced churn. Control new-buy evidence under frozen plan is unmet. Candidate implementation and scientific gate decisions remain separate.','calendar_correction':'Internal draft hardcoded wrong October first execution; prior script/note saved as control_continuity.before-calendar-fix.py and control-note.before-calendar-fix.json. Final uses actual account calendar, no account change.','auxiliary_inspection_error':'A later console inspection used nonexistent target-probe.parquet; corrected to native frozen_targets.parquet without any account rerun.'})
print(rows)

