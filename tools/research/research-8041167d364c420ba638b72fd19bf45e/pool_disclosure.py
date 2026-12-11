"""Input-only diagnostics: disclose actual residual-fitting populations."""
import pandas as pd
from quant_research.adapters.storage import write_json
from quant_research.lanes.fire_complements import FIRERound6
from quant_research.lanes.adapters import Context
from quant_research.continuity.session import reference
from study_v2 import SNAPSHOTS,OUT,REPORT
def main():
 a=FIRERound6(Context(SNAPSHOTS,initial_cash=1_000_000.));f=a.feature_frame().copy();r=f.groupby('formation_date')[['receivables_quality','cash_distribution']].rank(pct=True);f['collection_cash_support']=r.min(axis=1).where(r.notna().all(axis=1))
 raw=a.context.snapshot('stocks').table('formation_features').copy();raw.formation_date=pd.to_datetime(raw.formation_date);f=f.merge(raw[['formation_date','ts_code','momentum']],on=['formation_date','ts_code'],validate='one_to_one')
 days=pd.DatetimeIndex(sorted(raw.formation_date.unique()));days=days[(days>='2022-01-04')&(days<='2025-12-31')][::12]
 def pool(g,fields):
  p=g[g[['circ_mv','adv20','beta120','vol120','payout',*fields]].notna().all(axis=1)&g.circ_mv.gt(0)&g.adv20.gt(1e7)&g.payout.gt(0)].copy();return p[p.groupby('industry').ts_code.transform('size').ge(4)].copy()
 rows=[]
 for day in days:
  ff=f[f.formation_date.eq(day)];rr=raw[raw.formation_date.eq(day)];parent=pool(ff,['collection_cash_support']);confirm=pool(ff,['collection_cash_support','momentum']);mom=pool(rr,['momentum']);value=pool(rr,['value']);joint=pool(rr,['momentum','value'])
  rows.append({'date':str(day.date()),'accounting_parent_pool':len(parent),'confirmation_fit_pool':len(confirm),'confirmation_vs_parent_excluded':sorted(set(parent.ts_code)-set(confirm.ts_code)),'momentum_fit_pool':len(mom),'value_fit_pool':len(value),'blend_joint_fit_pool':len(joint),'blend_vs_momentum_excluded':sorted(set(mom.ts_code)-set(joint.ts_code)),'blend_vs_value_excluded':sorted(set(value.ts_code)-set(joint.ts_code))})
 proof={'rows':rows,'only_inputs_no_replay':True,'maximum_excluded':{k:max(len(x[k]) for x in rows) for k in ['confirmation_vs_parent_excluded','blend_vs_momentum_excluded','blend_vs_value_excluded']},'interpretation':'07 fits on momentum-nonmissing accounting pool;08 fits both style ranks on their intersection pool. These are the frozen actual definitions; differences from parents include eligibility/fitting-pool effects. source_qualified=12 in custom receipt denotes target rows, not qualified-stock pool; actual pool counts here and supplemental-availability.'}
 write_json(OUT/'pool-diagnostics.json',proof)
 text='# 补充候选实际拟合池核对\n\n07在拟合会计残差前要求动量非缺；08两榜均在动量和value交集池重新拟合，不预先假定等于03/04各自单特征池。未改冻结实现或重跑收益。\n\n最大排除数：'+str(proof['maximum_excluded'])+'。逐形成数量、实际排除名单见pool-diagnostics.json。父比较若出现非零差异，包含资格池和拟合池效应，不独归于价格门槛或两风格组合。\n\n自建receipt.source_qualified=12是10股+2债目标行数，不能称12个可用股票；真实来源池数量来自input_checks与本核对。\n\n| 日期 | 会计父池 | 07拟合池 | 03动量池 | 04价值池 | 08交集池 |\n|---|---:|---:|---:|---:|---:|\n'
 for x in rows:text+=f"| {x['date']} | {x['accounting_parent_pool']} | {x['confirmation_fit_pool']} | {x['momentum_fit_pool']} | {x['value_fit_pool']} | {x['blend_joint_fit_pool']} |\n"
 (REPORT/'pool-disclosure.md').write_text(text,encoding='utf8');print(proof['maximum_excluded'],flush=True)
if __name__=='__main__':main()
