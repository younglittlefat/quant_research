"""Read actual new-rule holdings, signed fills, and frozen preflight for every completed candidate."""
import argparse,json
from pathlib import Path
import pandas as pd
from quant_research.adapters.storage import RunStore,read_json,write_json
from quant_research.continuity.contracts import verify_ref,require
from quant_research.continuity.implementation import inspect_participation
from quant_research.continuity.session import reference
from workflow import context,MODELS,trial_name,SYMBOLS

def main(workspace):
 root,out,report,ledger=context(workspace);state=ledger.status()['state'];rows=[];budgets=[]
 for model in MODELS:
  t=state['trials'].get(trial_name(model))
  if not t or t['status']!='completed':continue
  trace=read_json(out/'candidates'/model/'target-precheck.json')['trace']
  budgets.append({'model':model,'formation_count':len(trace),'no_selected_asset_formations':sum(r['selected_assets']==0 for r in trace),'zero_target_gross_formations':sum(r['target_gross']==0 for r in trace)})
  p=verify_ref(t['evaluation_ref'],root);books=read_json(p.parent/'accounts.json')['accounts'];store=RunStore(p.parent)
  for role,book in books.items():
   if not role.startswith('candidate:'):continue
   tables,manifest=store.load_account(book['account_id'],book['identity'],required=True)
   check=book['identity']['implementation_check'];actual=inspect_participation(tables,check,book['identity']['delay'])
   require(actual==manifest['audit']['implementation'] and actual['status']=='passed','participation reconstruction mismatch')
   start=pd.Timestamp(check['declaration']['signal_start']);first=pd.Timestamp(actual['first_execution'])
   positions=tables['positions'];fills=tables['fills'];nav=tables['daily_account'].set_index('trade_date').reported_nav
   holding=positions[pd.to_datetime(positions.trade_date).ge(first)&positions.position_after.gt(0)]
   orders=fills[pd.to_datetime(fills.formation_date).ge(start)&fills.fill_quantity.ne(0)]
   assets={s:{'holding_days':int(holding[holding.ts_code.eq(s)].trade_date.nunique()),'new_signal_buys':int((orders.ts_code.eq(s)&orders.fill_quantity.gt(0)).sum()),'new_signal_sells':int((orders.ts_code.eq(s)&orders.fill_quantity.lt(0)).sum()),'average_nav_weight':float(positions[positions.ts_code.eq(s)].set_index('trade_date').market_value.reindex(nav.index,fill_value=0).div(nav).mean())} for s in SYMBOLS}
   rows.append({'trial_id':t['trial_id'],'role':role,'account_id':book['account_id'],'implementation_check':check,'rebuilt_participation':actual,'optional_asset_realization':assets,'manifest_ref':reference(store.root/'accounts'/book['account_id']/'manifest.json')})
 require(len(rows)==15,'audit after all five candidates complete')
 write_json(report/'receipts/actual-implementation.json',{'run_id':out.name,'candidate_scenarios':len(rows),'base_warmup':False,'rows':rows,'shared_budget_controls':budgets,'scope':'All carriers optional by frozen hypothesis; counts describe realization and are not intervention-block or power counts.'})
 text='# 共同预算控制与真实实现补充\n\n原plan和逐候选复盘保持不变。角色名no_trend沿用旧接口，本轮实际含义是移除横截面选择、保留候选当期目标总预算的全池分配；候选无任何选中资产时，它也保持现金。它并非移除一切信号信息的恒定风险组合。重新施加单资产/风险上限及整手漂移后实际暴露仍可不同，因此收益差不是严格同实际风险的因果识别。所有报告所列直接父/反向/未加权控制分别保留自己的定义，不受此标签误导。\n\n|候选|形成点|无选中资产|零目标gross|\n|---|---:|---:|---:|\n'
 for b in budgets:text+=f"|{b['model']}|{b['formation_count']}|{b['no_selected_asset_formations']}|{b['zero_target_gross_formations']}|\n"
 text+='\n15个候选情景均从冻结身份重建implementation检查，与原manifest审计一致；全部实际买卖按有符号数量读取，未把卖单丢弃。首次新信号和执行时点、可选资产持有天数/新信号买卖笔数/平均NAV权重见receipts/actual-implementation.json。这些描述不替代原有效20日干预区块和功效判断。\n'
 (report/'control-and-implementation.md').write_text(text,encoding='utf-8')
 print(json.dumps({'candidate_scenarios':len(rows),'all_rebuilt_checks':'passed'}))

if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--workspace',required=True);main(p.parse_args().workspace)
