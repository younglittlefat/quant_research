"""Verify the observed family-book serialization defect without changing trades."""
from importlib.util import spec_from_file_location,module_from_spec
from pathlib import Path
from io import BytesIO
import shutil
import time
import pandas as pd
from quant_research.adapters.storage import read_json,write_json
from quant_research.continuity.central_ledger import MySQLResearchLedger
from trend_early_definitions import file_ref,read_reference
from trend_history_early_portfolios import native_specs
from trend_family_cash import replay_family
from trend_family_audit import audit_family

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'artifacts/trend-history-capital-v1'

def main():
    started=time.perf_counter();folder=OUT/'input-finalization/early45-serialization-repair'
    failed='TREND-HISTORY-EARLY-FUNDED-45';prior_root=OUT/failed/'155514a6e9e64b05928715c70e9f347f'
    contract=read_json(OUT/(failed+'-contract.json'))
    request=read_json(prior_root/'requests/d4d09a304a603e1e9ffcd7da584942b5bb1ca68bcf5c43cef5fc5d7bfe0f3a53.json')
    assert not (folder/'repair.json').exists()
    shutil.copyfile(request['package_path'],folder/'failed-partial-package.zip')
    spec=spec_from_file_location('prior_family_cash',folder/'prior-trend_family_cash.py')
    old=module_from_spec(spec);spec.loader.exec_module(old)
    workload=read_reference(contract['workload_ref']);gate=read_reference(contract['execution_admission_ref'])
    record=request['record'];specs=native_specs(record,workload)
    cohort=next(c for c in request['cohorts'] if c['window_id']=='wf_01_20210103_20220103')
    scopes=read_reference(gate['family_flow_scopes_ref'])
    scope=next(r for r in scopes['records'] if r['cohort']['window_id']==cohort['window_id'])
    flow=pd.read_parquet(scope['state_ref']['path']).set_index('trade_date')
    flow.index=pd.to_datetime(flow.index).strftime('%Y-%m-%d')
    dates=pd.DatetimeIndex(request['dates'])
    dates=dates[(dates>=pd.Timestamp(cohort['formation_start']))&(dates<=pd.Timestamp(cohort['end_date']))]
    base={c['component_id']:c['weight'] for c in record['components']};checks=[]
    for variant,cost,delay in [('normal',1.,1),('cost',2.,1),('delay',1.,2)]:
        before=old.replay_family(specs,dates,base,record['allocation_policy'],cost=cost,delay=delay,flow_state=flow)
        after=replay_family(specs,dates,base,record['allocation_policy'],cost=cost,delay=delay,flow_state=flow)
        assert audit_family(before,specs,flow_state=flow)==audit_family(after,specs,flow_state=flow)
        assert before.keys()==after.keys();restored={}
        for name,frame in after.items():
            left=before[name].copy();right=frame.copy()
            if name=='corporate_actions':
                # Formatting only: exact rational values and all economic columns agree.
                from fractions import Fraction
                assert left.share_ratio.map(lambda x:Fraction(str(x))).equals(right.share_ratio.map(lambda x:Fraction(str(x))))
                left=left.drop(columns='share_ratio');right=right.drop(columns='share_ratio')
            if name=='execution_contract':
                left=left.drop(columns='engine_version');right=right.drop(columns='engine_version')
            pd.testing.assert_frame_equal(left,right,check_exact=True)
            buffer=BytesIO();frame.to_parquet(buffer,index=False,compression='zstd')
            restored[name]=pd.read_parquet(BytesIO(buffer.getvalue()))
        assert audit_family(restored,specs,flow_state=flow)==audit_family(after,specs,flow_state=flow)
        checks.append(dict(variant=variant,tables=len(after),economic_tables_exact=True,roundtrip_audit='passed'))
    names=['trend_family_cash.py','trend_history_early_batch.py']
    prior={n:file_ref(folder/('prior-'+n)) for n in names}
    for n,ref in prior.items():assert ref['sha256']==next(r['sha256'] for r in contract['implementation_refs'] if Path(r['path']).name==n)
    body=dict(status='passed',failed_trial=failed,reason='Repair only mixed share_ratio metadata types in dynamic family book serialization; keep all failed45 consumption and original books.',
        changed_economic_tables=0,prior_code_refs=prior,current_code_refs={n:file_ref(ROOT/'tools'/n) for n in names},
        prior_contract_ref=file_ref(OUT/(failed+'-contract.json')),failure_ref=file_ref(prior_root/'failure.json'),
        failed_partial_ref=file_ref(folder/'failed-partial-package.zip'),request_ref=file_ref(prior_root/'requests/d4d09a304a603e1e9ffcd7da584942b5bb1ca68bcf5c43cef5fc5d7bfe0f3a53.json'),
        cohort=cohort,checks=checks,verification_code_ref=file_ref(__file__),seconds=time.perf_counter()-started,data_calls=0,
        reuse_boundary='Unchanged native/hold account execution and static aggregation only; dynamic family packages are not reused under the new engine identity.')
    write_json(folder/'repair.json',body)
    ledger=MySQLResearchLedger('trend_following',workspace=ROOT)
    bundle=ledger.store.freeze_tree(folder)
    print(dict(status='passed',checks=len(checks),seconds=body['seconds'],bundle=bundle))

if __name__=='__main__':main()
