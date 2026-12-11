from common import *
import shutil,json
from copy import deepcopy
from quant_research.adapters.central import CentralStore
l=MySQLResearchLedger(LANE,workspace=ROOT)
with session.session_scope(l) as timer,timer.stage('replacement_source_history_and_draft'):
 defs=read_json(ART/'frozen-designs.json');active=deepcopy(defs);active['definitions']=defs['definitions'][:3];write_json(ART/'active-designs.json',active)
 rows=[read_json(ART/'candidates'/d['item_id']/'target-probe.json') for d in active['definitions']];write_json(REPORT/'receipts/target-audit-summary.json',{'rows':rows,'partial':True,'failed_zero_accounts':['AER247-04','AER247-05']})
 for i in (4,5):
  item='AER247-%02d'%i;f=ART/'candidates'/item;P=provider();kind=P.KINDS[i-1];ts={r:__import__('pandas').read_parquet(f/('targets-'+r+'.parquet')) for r in P.ROLES[kind]};zero={'item_id':item,'candidate_accounts':0,'trial_registered':False,'reason':'candidate and prespecified mechanism-removal matched control identical full609x44 targets. Increment hypothesis not implemented; not N/M.','maximum_gap':{r:float((ts['information']-ts[r]).abs().to_numpy().max()) for r in P.ROLES[kind] if r!='information'},'failed_command_ref':ref(ART/('target-probe-repair01.command.json' if i==4 else 'target-tail.command.json'))};dest=REPORT/'candidates'/item/'zero-account-rejection-final.json';write_json(dest,zero);session.record_delivery(l,item_id=item,classification='variant',status='blocked',result_ref=ref(dest))
 paths=[ROOT/'reports/research-d0cdf2d5405b44b0bc19731a2ddba6c7/candidates/AER228-01/plan.md',ROOT/'reports/research-d0cdf2d5405b44b0bc19731a2ddba6c7/candidates/AER228-01/review.md',ROOT/'reports/research-d0cdf2d5405b44b0bc19731a2ddba6c7/candidates/AER228-04/plan.md',ROOT/'reports/research-0df4abb9548a4e4192b90a07c4f0f467/candidates/AER230-02/plan.md',ROOT/'reports/research-0df4abb9548a4e4192b90a07c4f0f467/candidates/AER230-02/review.md',ROOT/'reports/research-f639779ade4b4ff2b87f42f33ff0b9b3/candidates/AER236-05/plan.md',ROOT/'reports/research-f639779ade4b4ff2b87f42f33ff0b9b3/candidates/AER236-05/review.md']
 store=CentralStore();resolved=store.resolve_many(file_hash(x) for x in paths);originals=[]
 for x in paths:
  dst=ART/'restored-originals/replacement-history'/x.relative_to(ROOT);dst.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(resolved[file_hash(x)],dst);assert file_hash(dst)==file_hash(x);originals.append({'git_ref':ref(x),'restored_ref':ref(dst)});print(str(x.relative_to(ROOT)),file_hash(x));print(x.read_text(encoding='utf8'))
 write_json(ART/'replacement-history.json',{'originals':originals,'source_ref':ref(ART/'source-audit.json'),'new_target_or_return_before_draft':False})