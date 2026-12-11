"""Explicit item-selection shell around the frozen native runner, no economic edits.

The copied _run_campaign function differs in one loop selector only. All runtime,
plan, target, workload, replay, audit, result and statistical checks remain native.
"""
import argparse,inspect
from pathlib import Path
import quant_research.runner as native
from quant_research.adapters.storage import read_json,write_json
from quant_research.continuity.session import reference,session_scope
from study_v2 import ROOT,OUT,REPORT,ledger,adapter

def run(selected):
 assert selected and set(selected)<=set(['FIRE44-03','FIRE44-04'])
 original=native._run_campaign;source=inspect.getsource(original)
 old='for experiment,key in list(zip(adapter.specs,adapter.keys))[:limit]:'
 new='for experiment,key in [pair for pair in list(zip(adapter.specs,adapter.keys))[:limit] if pair[0].item_id in SELECTED_ITEMS]:'
 assert source.count(old)==1
 patched=source.replace(old,new);path=Path(__file__).with_name('native_selected_loop.py')
 if path.exists():assert path.read_text(encoding='utf8')==patched
 else:path.write_text(patched,encoding='utf8')
 namespace=dict(native.__dict__);namespace['SELECTED_ITEMS']=set(selected);exec(compile(patched,str(path),'exec'),namespace)
 l=ledger();a=adapter();contracts=l.mandate(l.status()['state'])['constraints'];assert contracts['holding_sessions']==[60,60]
 for key in ['broad_momentum','broad_value']:
  for direction in a.target_directions.values():
   t,d=a.targets(key,direction);assert d['mode']=='formation60' and len(d['decisions'])==17 and '518880.SH' not in set(t.ts_code)
   assert all(a.market.calendar.get_loc(day2)-a.market.calendar.get_loc(day1)==60 for day1,day2 in zip(d['decisions'][:-1],d['decisions'][1:]))
   assert all(a.market.calendar.get_loc(day)+2<len(a.market.calendar) for day in d['decisions'])
 receipt={'selected':selected,'wrapper_ref':reference(Path(__file__)),'native_source_ref':reference(ROOT/'src/quant_research/runner.py'),'selected_function_ref':reference(path),'only_change':{'from':old,'to':new},'preserved':'native guard_campaign runtime, full original plan equality, target preflight, account identity, original workload, replay/audit, Base, statistical and delivery checks','contract_assets_frequency_T2_checks':True}
 name='resume-'+','.join(selected)+'.json';write_json(REPORT/'receipts'/name,receipt)
 native._run_campaign=namespace['_run_campaign']
 try:
  with session_scope(l):r=native.run_campaign(a,OUT/'campaign',feasibility=read_json(OUT/'feasibility.json'))
 finally:native._run_campaign=original
 print('selected completed',len(r),flush=True)
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('items',nargs='+');args=p.parse_args();run(args.items)
