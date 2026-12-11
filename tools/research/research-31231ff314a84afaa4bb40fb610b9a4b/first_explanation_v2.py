from common import *
from quant_research.adapters.storage import read_json,write_json
from quant_research.continuity.session import reference
m=read_json(OUT/'analysis/FIRE76-01/metrics.json');f=REPORT/'candidates/FIRE76-01';j=read_json(f/'judgment.json');by={r['role']:r for r in m['roles']}
assert (f/'review.md').exists() and (REPORT/'receipts/FIRE76-01-review-order.json').exists()
assert all(z['annual_return_gap']<0 for c in ('control','parent','extra')for z in m['comparisons'][c].values())
cs=m['exposures']['candidate']['stocks'];ls=m['exposures']['parent']['stocks']
j['findings']=j['findings'].replace('同暴露原值低方差',f'同源池、同事前50/35/15配置的原值低方差控制（实际平均股票暴露候选{100*cs:.3f}%、控制{100*ls:.3f}%，并不完全相同）')
j['controls']=j['controls'].replace('此处连局部增量优势也未观察到', '在全期五情景对三项必要强控均未观察到正年化增量；年度切片存在局部正差，不据此否定所有阶段')
counts={r:{'forced_sales':by[r]['forced_sales'],'native_reserve_flag_days':by[r]['reserve_breaches']}for p in ('candidate','control','parent','extra','base:candidate')for r in (p+'_withdrawal',p+'_withdrawal_cost')}
j['controls']+= ' 原账强卖普通/双费：candidate0/0、低beta control0/0、低方差 parent2/1、自身偏度 extra3/1、Base0/0；全部这些角色原生flag与固定8万元不足日均0。强卖可恢复现金，因此储备0不等强卖0。'
write_json(f/'judgment-v2.json',j)
write_json(f/'explanation-correction.json',{'previous_judgment_ref':reference(f/'judgment.json'),'previous_review_ref':reference(f/'review.md'),'correction':'Same sourcepool and predeclared configuration, actualexposure differs; lackofincrement limitedtofullperiod necessarycontrol fivecases, annualslices canpositive; all forcedsale counts separatefrom reserveflags. 13positivequantity slots is correct originalaccount reading and retained. Parent initial12generalization withdrawn separately.','actual_withdrawal_counts':counts,'slot_probe_ref':reference(OUT/'analysis/FIRE76-01/positive-slot-direct-probe.json'),'accounts_recomputed':0,'definitions_changed':False})
print('First report explanation v2 linked; correct actual13slots retained; no accounts replayed',flush=True)
