"""Preserve the failed transport and verify a serialization-only repair."""
from copy import deepcopy
from io import BytesIO
from pathlib import Path
import importlib.util
import shutil
import sys
import time
import zipfile

import pandas as pd
import pyarrow

from quant_research.adapters.storage import read_json, write_json
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity.contracts import require, verify_ref
from trend_early_account import replay_native, audit_native
from trend_early_definitions import file_ref, read_reference
from trend_funded_packages import BookWriter, load_book

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'artifacts/trend-history-capital-v1'
PREP=OUT/'input-preparation-final'


def main():
    started=time.perf_counter()
    folder=PREP/'early-admission43-repair-v1'
    require(not (folder/'repair.json').exists(),'Repair already recorded')
    ledger=MySQLResearchLedger('trend_following',workspace=ROOT)
    state=ledger.status()['state'];trial=state['trials']['TREND-HISTORY-EARLY-ADMISSION-43']
    require(state['lease'] is None and trial['status']=='blocked','Inspect current failed admission')
    root=OUT/trial['trial_id']/'b502b635568c4a53ab2e213b3675084f'
    request=read_json(root/'requests/159813.SZ.json');contract=read_reference(request['contract_ref'])
    old_ref=next(r for r in contract['implementation_refs'] if Path(r['path']).name=='trend_early_account.py')
    prior=folder/'prior-trend_early_account.py'
    require(file_ref(prior)['sha256']==old_ref['sha256'],'Prior implementation identity differs')
    spec=importlib.util.spec_from_file_location('early43_prior_account',prior)
    old=importlib.util.module_from_spec(spec);sys.modules[spec.name]=old;spec.loader.exec_module(old)
    source=request['source'];quotes=pd.read_parquet(verify_ref(source['quotes_ref'],ROOT))
    signal=pd.read_parquet(verify_ref(source['signal_ref'],ROOT))
    events=[e for e in read_reference(request['events_ref']) if e['symbol']=='159813.SZ']
    dates=pd.DatetimeIndex(request['dates']);records=[]
    writer=BookWriter(folder/'159813-repaired.zip',dict(purpose='failed43 engineering serialization repair',
        original_request_ref=file_ref(root/'requests/159813.SZ.json'),prior_code_ref=file_ref(prior),
        repaired_code_ref=file_ref(ROOT/'tools/trend_early_account.py')))
    for variant,cost,delay in [('normal',1.,1),('cost',2.,1),('delay',1.,2)]:
        kwargs=dict(initial_cash=37113.,cost=cost,delay=delay,policy_kind='buy_hold')
        before,before_audit=old.replay_native(None,{},signal,quotes,events,dates,**kwargs)
        try:before['corporate_actions'].to_parquet(BytesIO(),index=False)
        except pyarrow.ArrowTypeError as exc:prior_error=dict(type=type(exc).__name__,reason=str(exc))
        else:raise AssertionError('Original mixed-ratio failure no longer reproduced')
        after,checked=replay_native(None,{},signal,quotes,events,dates,**kwargs)
        for name in before:
            if name=='corporate_actions':
                pd.testing.assert_frame_equal(before[name].drop(columns='share_ratio'),after[name].drop(columns='share_ratio'),check_exact=True)
            elif name=='execution_contract':
                pd.testing.assert_frame_equal(before[name].drop(columns='engine_version'),after[name].drop(columns='engine_version'),check_exact=True)
            else:pd.testing.assert_frame_equal(before[name],after[name],check_exact=True)
        require(before_audit==checked,'Economic audit changed')
        write_json(folder/(variant+'-prior-action-types.json'),[
            dict(value=str(v),python_type=type(v).__name__) for v in before['corporate_actions'].share_ratio])
        restored=writer.add('engineering_full',variant,after,kwargs,checked)
        require(audit_native(restored,quotes,events,signal)==checked,'Restored corrected audit differs')
        records.append(dict(variant=variant,prior_error=prior_error,all_currency_share_fill_decision_tables_exact=True,
            corporate_action_values_exact_except_string_encoding=True,audit=checked))
    package_ref=writer.finish(dict(status='passed',candidate_returns_computed=0))
    obj=ledger.store.stage_object(Path(package_ref['path']));obj['sources']=['quant-research:trend-history-capital-v1/early43-repair/159813.zip']
    ledger.store.register_objects([obj]);nas=ledger.store.resolve(obj['sha256'])
    with zipfile.ZipFile(nas) as archive:
        for record in records:
            tables,entry=load_book(archive,'engineering_full',record['variant'])
            require(audit_native(tables,quotes,events,signal)==entry['audit'],'NAS repair audit differs')
    shutil.copyfile(__file__,folder/Path(__file__).name)
    result=dict(status='passed',source_symbol='159813.SZ',failed_trial=trial['trial_id'],
        failure_ref=file_ref(root/'failure.json'),failure_log_ref=file_ref(root/'logs/159813.SZ.log'),
        prior_code_ref=file_ref(prior),repaired_code_ref=file_ref(ROOT/'tools/trend_early_account.py'),
        records=records,package_ref=package_ref,nas_package_sha256=obj['sha256'],
        boundary='Serialization and metadata audit repair only. Original mixed scalar representations fail PyArrow. Exact CNY/share/fill/decision equality on the actual failed source holds on all three paths. No candidate definition return or new economic judgment.',
        seconds=time.perf_counter()-started,data_calls=0,candidate_returns_computed=0)
    write_json(folder/'repair.json',result)
    bundle=ledger.store.freeze_tree(folder)
    ledger.reflect(dict(trial_id=trial['trial_id'],observed='159813.SZ source transport failed at Parquet mixed-type share_ratio serialization; no selected candidate execution began.',
        explanation='Exact source ratio text is now retained consistently in action tables; actual failed source reproduces the old error and passes three repaired ZIP/NAS roundtrips with every economic table exactly equal.',
        next_action='Register a separate repaired engineering admission using fresh fixtures; retain43 failed attempt and all reserved consumption.',
        memory_application='Do not classify infrastructure serialization failure as a negative strategy result or reset budgets.',
        failure_boundary='Engineering transport serialization;130 candidate definitions remain unevaluated.',learning_refs=[file_ref(folder/'repair.json'),bundle]))
    ledger.converge(dict(direction_id=trial['direction_id'],verdict='inconclusive',
        reason='The failed engineering transport has a verified serialization repair, without candidate evidence.',
        failure_boundary='No candidate performance judgment; complete new engineering admission first.',
        reopen_condition='Fresh registered code/fixture identity, all58 source transports and independent NAS reconstruction.',
        next_action='Register the repaired early native source-interface admission.'))
    after=ledger.status()['state'];require(after['used']==state['used'],'Repair reflection changed prior usage')
    write_json(OUT/'early43-repair-receipt.json',dict(bundle=bundle,repair_ref=file_ref(folder/'repair.json'),
        failed_attempts=deepcopy(trial['attempts']),prior_used=state['used'],after_used=after['used']))
    print(dict(status='passed',seconds=result['seconds'],bundle=bundle,candidate_returns_computed=0),flush=True)


if __name__=='__main__':main()
