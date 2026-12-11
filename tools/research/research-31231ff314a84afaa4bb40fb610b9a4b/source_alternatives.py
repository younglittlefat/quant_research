import sys
from pathlib import Path
sys.path.insert(0,str(Path('tools/research/research-31231ff314a84afaa4bb40fb610b9a4b').resolve()))
from sources import *
from quant_research.lanes.adapters import Context
from quant_research.lanes.fire_complements import FIRERound6
a=FIRERound6(Context(SNAPSHOTS,initial_cash=1e6));f,ev,A,same,C=load(a)
for fields in [['n_cashflow_act','n_disp_subs_oth_biz','c_pay_acq_const_fiolta'],['n_cashflow_act','c_paid_invest','c_disp_withdrwl_invest','c_pay_acq_const_fiolta']]:
 FIELD_SETS[KEYS[4]]=fields
 print(fields,[(str(d.date()),len(eligible(f,d,ev,a,A,same,C,KEYS[4])[0])) for d in a.evaluation_sessions[::60]],flush=True)
