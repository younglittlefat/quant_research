from common import *
import json,ast,shutil,pandas as pd
l=MySQLResearchLedger(LANE,workspace=ROOT)
with session.session_scope(l) as timer,timer.stage('preserve_failed_original_and_window_display_correction'):
 # The initial probe failure stops before accounts. Restore its exact JSON bytes
 # from the original failure log after the repair probe reused the check filename.
 old=read_json(REPORT/'receipts/capital-repair-direction.json')['original_zero_account_lot_failure'];line=[z for z in (ART/'blind-probe.stderr.txt').read_text(encoding='utf8').splitlines() if z.startswith('AssertionError:')][-1];failure=ast.literal_eval(line.split('AssertionError: ',1)[1])[2];dest=ART/'candidates/AER250-02/lot-check-original-failure.json';write_json(dest,failure);assert file_hash(dest)==old['sha256'];obj=l.store.stage_object(dest,file_hash(dest));l.store.register_objects([obj]);copy=ART/'independent-readback/original-zero-account-lot-failure.json';copy.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(l.store.resolve(file_hash(dest)),copy);assert file_hash(copy)==old['sha256'];write_json(REPORT/'receipts/original-capital-failure-preservation.json',{'original_ref':old,'restored_exact_ref':ref(dest),'independent_readback_ref':ref(copy),'source_original_log':ref(ART/'blind-probe.stderr.txt'),'restoration_reason':'repair probe reused lot-check filename; old exact bytes restored from original logged dict, SHA identical. No source/account/historical result changed.','zero_account_failure':True})
 f=ART/'candidates/AER250-02';p=read_json(f/'plan-input.json');shutil.copyfile(f/'plan-input.json',f/'plan-input-pre-original-ref-restoration.json')
 for r in p['data_refs']:
  if r==old:r['path']=str(dest)
 p['data_refs']+=[ref(REPORT/'receipts/original-capital-failure-preservation.json')];write_json(f/'plan-input.json',p)
 rp=REPORT/'candidates/AER250-01';audit=read_json(rp/'mechanism-audit.json');orig=ref(rp/'mechanism-audit.json');t=pd.read_parquet(ART/'candidates/AER250-01/targets-information.parquet');meta=provider().metadata_panel(Path(read_json(ART/'contract.json')['benchmarks']['deployed']['config']['decisions_ref']['path']));meta=meta.reindex(t.index);start=pd.Timestamp(read_json(ART/'candidates/AER250-01/target-probe.json')['signal_start']);codes=sorted(set(meta.loc[start:,'broad'])|set(meta.loc[start:,'reference'])|{provider().BROAD,provider().TEN});changes=[]
 for key,z in audit['native_scenarios'].items():
  z['sources']={c:v for c,v in z['sources'].items() if c in codes}
  if z.get('budget_mapping'):
   prior=z['budget_mapping']['actual_metadata_carriers'];z['budget_mapping']['actual_metadata_carriers']=codes;changes.append({'role':key,'old_display_codes':prior,'current_window_codes':codes,'active_formation_days_unchanged':z['budget_mapping']['active_formation_days'],'target_gap_unchanged':z['budget_mapping']['information_threshold_max_target_gap']})
 for role,z in audit['raw_formation']['role_states'].items():
  tr=pd.read_parquet(ART/'candidates/AER250-01'/('targets-'+role+'.parquet'));z['target_positive_days']={c:int(tr.loc[start:,c].gt(1e-12).sum()) for c in codes}
 audit['display_correction']={'original_audit_ref':orig,'exact_metadata_range':['2021-07-01','2023-12-29'],'no_economic_account_rerun':True,'main_82_budget_formation_and_fill_counts_unchanged':True,'changes':changes};write_json(rp/'mechanism-audit-v3.json',audit);(rp/'metadata-window-addendum-v3.md').write_text('# 01 元数据窗口精确附注v3\n\n原audit SHA '+orig['sha256']+' 保留。原carrier显示汇总读至2026，现严格reindex609目标窗及signal:end，当前载体'+','.join(codes)+'；source-positive形成日按同窗重新汇总。每日allowed map原已reindex609，真实82预算差形成、逐pair新买/映射持有和目标差全部保持，未重算账户。对应完整审计v3 SHA '+file_hash(rp/'mechanism-audit-v3.json')+'。\n',encoding='utf8',newline='\n')
 print(json.dumps({'original_failed_lot_restored':ref(dest),'audit_v3':ref(rp/'mechanism-audit-v3.json'),'current_window_codes':codes,'budget_formations':82}))
