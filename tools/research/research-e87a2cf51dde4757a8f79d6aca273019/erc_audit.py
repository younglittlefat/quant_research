from common import *
import numpy as np,pandas as pd,json
from quant_research.adapters.storage import RunStore
f=ART/'candidates/AER248-01';rp=REPORT/'candidates/AER248-01';P=provider();l=MySQLResearchLedger(LANE,workspace=ROOT)
with session.session_scope(l) as timer,timer.stage('erc_implementation_audit'):
 source=read_json(ART/'source-audit.json');returns=pd.read_parquet(source['returns_ref']['path']).set_index('trade_date');returns.index=pd.to_datetime(returns.index);t=pd.read_parquet(f/'targets-information.parquet');receipt=pd.read_parquet(f/'target-receipt-information.parquet');forming=receipt.loc[receipt.risk_ready & receipt.selection_updated.fillna(False).astype(bool)];accounts=read_json(f/'evaluation/accounts.json');store=RunStore(f/'evaluation/run');codes=[P.CN,P.TEN,P.GOLD];rows=[];scenario={}
 def residual(w,s):
  w=np.asarray(w,float);variance=float(w@s@w)
  if not np.isfinite(w).all() or not np.isfinite(variance) or variance<=P.TINY:return None
  rc=w*(s@w)/variance;return {'relative_rc':dict(zip(codes,map(float,rc))),'maximum_relative_residual':float(np.max(np.abs(rc-1/3)))}
 for _,rr in forming.iterrows():
  date=pd.Timestamp(rr.formation_date);s=returns.loc[:date].iloc[-63:][codes].cov().to_numpy(float);w=t.loc[date,codes].to_numpy(float);v=residual(w,s);rows.append({'formation_date':str(date.date()),'target_rc':v,'solver_receipt_residual':float(rr.erc_same_date_relative_residual)})
 assert len(rows)==28 and all(x['target_rc']['maximum_relative_residual']<=1e-8 for x in rows)
 for name,lag in [('normal',1),('cost',1),('delay',2)]:
  a=accounts['information:'+name];tables,_=store.load_account(a['account_id'],a['identity'],required=True);p=tables['holding_ledger'].copy();p.trade_date=pd.to_datetime(p.trade_date);items=[]
  for x in rows:
   date=pd.Timestamp(x['formation_date']);position=t.index.get_loc(date);row={'formation_date':str(date.date()),'execution_lag_sessions':lag}
   if position+lag>=len(t.index):row.update(status='missing',reason='execution date outside cohort');items.append(row);continue
   hd=t.index[position+lag];h=p.loc[p.trade_date.eq(hd)&p.ts_code.isin(codes)].groupby('ts_code').market_value_cny.sum().reindex(codes,fill_value=0.);s=returns.loc[:date].iloc[-63:][codes].cov().to_numpy(float);v=residual(h.to_numpy(float),s);row.update(holding_date=str(hd.date()),holding_market_values_cny={c:float(h[c]) for c in codes},holding_relative_rc=v,status='aligned' if v else 'missing',reason=None if v else 'no finite positive three-leg variance');items.append(row)
  values=[x['holding_relative_rc']['maximum_relative_residual'] for x in items if x.get('holding_relative_rc')];scenario[name]={'rows':items,'aligned_formations':len(values),'missing_formations':len(items)-len(values),'mean_relative_rc_residual':float(np.mean(values)) if values else None,'maximum_relative_rc_residual':float(max(values)) if values else None}
 body={'formed_targets':rows,'formations':28,'target_max_relative_residual':max(x['target_rc']['maximum_relative_residual'] for x in rows),'actual_holdings':scenario,'receipt_ref':ref(f/'target-receipt-information.parquet'),'accounts_ref':ref(f/'evaluation/accounts.json'),'return_ref':source['returns_ref'],'scope':'Same S_T63 sample covariance for target and actual holdings at official T+1 or T+2 close after scheduled execution; mark drift by execution close is included. Relative RC uses three mechanism asset market values; zero cash or uniform rescaling cancels algebraically. Share lots and actual relative price/share drift may change RC. 546 ready-date residual includes28 resets plus518 held-weight dates and is not a solver-failure statistic.'};write_json(rp/'erc-implementation-audit.json',body)
 lines=['# ERC形成与实际持仓实施补充','',f"28个selection_updated真实形成日，目标在各自S_T下最大相对RC残差{body['target_max_relative_residual']:.12g}，全部<=1e-8。此前546个ready日汇总包括518个非重算日，其最大0.301038/均0.060427不是求解失败。"]
 for k,x in scenario.items():lines.append(f"{k}按官方T+{1 if k!='delay' else 2}映射执行后收盘实仓：{x['aligned_formations']}形成对齐，缺失{x['missing_formations']}；同S_T最大/平均相对RC残差{x['maximum_relative_rc_residual']:.6f}/{x['mean_relative_rc_residual']:.6f}。")
 lines += ['','现金与统一标量封顶均在相对RC分子、分母同次缩放而抵消，不能单凭高现金说ERC被破坏。实际三腿相对比例因整手、执行后收盘价格和份额漂移改变才产生偏离。这里使用执行后收盘市值，不冒称原始开盘瞬间持仓；未做新账户或新控制。原review字节保持，最终总表引用本附注。']
 (rp/'erc-implementation-addendum.md').write_text('\n\n'.join(lines)+'\n',encoding='utf8');print(json.dumps({'formations':28,'target_max':body['target_max_relative_residual'],'actual':{k:{z:x[z] for z in ('aligned_formations','missing_formations','mean_relative_rc_residual','maximum_relative_rc_residual')} for k,x in scenario.items()}},ensure_ascii=False))
