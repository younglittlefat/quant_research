"""Register original rejected workloads with no replay; retain denominator."""
from quant_research.adapters.storage import RunStore,read_json
from quant_research.adapters.research_efficiency import workload_rows
from quant_research.core.experiment import canonical_hash
from quant_research.runner import account_identity,computation_identity
from quant_research.continuity.campaign_delivery import prepare_base
from quant_research.continuity.session import reference,register_campaign_comparison,record_delivery
from study_v2 import OUT,ledger,adapter
def main():
 l=ledger();a=adapter();root=OUT/'campaign/bank_fire_cashflow';plan=read_json(root/'plan.json');pid=canonical_hash(plan);comp=computation_identity(a)
 for e,key in zip(a.specs,a.keys):
  if e.item_id not in ['FIRE44-02','FIRE44-05']:continue
  pairs={r:a.targets(key,d) for r,d in a.target_directions.items()}
  def identify(t,d,c,delay,w):
   i=account_identity(a,t,d,cost=c,delay=delay,withdrawal=w,computation_files=comp);return i,canonical_hash(i)
  inventory={r:{'identity':i,'account_id':n} for r,k,c,d,w in a.account_jobs for i,n in [identify(*pairs[k],c,d,w)]}
  bases,_,equivs=prepare_base(l,a,plan,e,inventory)
  workload=workload_rows(a.lane,e.item_id,pairs,a.account_jobs,identify);folder=root/'items'/e.item_id
  workload.update(item_id=e.item_id,plan_id=pid,native_accounts=inventory,base_accounts=bases,base_equivalences=equivs,computation_files=comp,result_path=str((folder/'result.json').resolve()))
  RunStore(folder).freeze('workload.json',workload);spec=register_campaign_comparison(l,plan_ref=reference(root/'plan.json'),workload_ref=reference(folder/'workload.json'),account_root=OUT/'campaign/_accounts')
  failure={'item_id':e.item_id,'delivery_comparison_id':spec['comparison_id'],'status':'blocked','reason':'candidate daily carry and gold not authorized by original60day/allowedasset mandate; no replay; original plan retained','accounts_executed':0,'workload_ref':reference(folder/'workload.json')};RunStore(folder).freeze('contract-rejection.json',failure)
  record_delivery(l,item_id=spec['comparison_id']+':contract-rejected',comparison_id=spec['comparison_id'],classification='variant',status='blocked',result_ref=reference(folder/'contract-rejection.json'));print(e.item_id,'blocked zero execution',flush=True)
if __name__=='__main__':main()
