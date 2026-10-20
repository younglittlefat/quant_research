"""UNEXECUTED exact13 source-read/delegated PURE Parent wrapper. Default STOP.

No target generation, runner/campaign, financial replay or Source/research write.
The original WG tools and their full checkpoint/guard/hash gates remain intact.
"""
from pathlib import Path
from types import SimpleNamespace
import argparse
import hashlib
import importlib.util
import json
import os
import sys
import traceback

P = Path('D:/git/quant-research-period-coverage-20261006')
WG = Path('D:/git/quant-research-period-pilot-gaps-20261008')
WA = Path('D:/git/quant-research-period-history-scopes-20261006')
B = 'all-lane-period-coverage-20261006'
TOOLS = WA/'tools'/B/'native-AER-after24203-finite13-PURE-associated-v2-static-20261014'
REPORT = WA/'reports'/B/'native-AER-after24203-finite13-PURE-static-20261014'
TOOL_PINS = {
    'native_after24203_context.py': '73a00729b8406a9c2527e8b68e3d2cd13c61a534a6a7a906bc40fbb33bb22f5f',
    'freeze_native_AER_after24203_pure.py': '3b343843b50e02f53f280de59a05191d8818f4103a9b9a52b65350cf56cd21a4',
    'prepare_native_AER_after24203_pure.py': 'fb0507040ef400d04713db31f61eb2b5b49cebc2e755fc2d77ca1715f809afde',
}
SELECTION_SHA = 'ac0b15273b6f195f1404be80682ab5e6d2c2061d29bc130ef94c556af2364626'


def ref(path):
    path = Path(path).resolve()
    h = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(1024*1024), b''):
            h.update(block)
    return {'path': str(path), 'sha256': h.hexdigest(), 'bytes': path.stat().st_size}


def checked(r):
    actual = ref(r['path'])
    assert actual['sha256'] == r['sha256']
    assert 'bytes' not in r or actual['bytes'] == r['bytes']
    return Path(actual['path'])


def read(r):
    return json.loads(checked(r).read_text('utf-8-sig'))


def module(name):
    path = TOOLS/(name+'.py')
    assert ref(path)['sha256'] == TOOL_PINS[path.name]
    spec = importlib.util.spec_from_file_location(name, path)
    result = importlib.util.module_from_spec(spec)
    sys.modules[name] = result
    spec.loader.exec_module(result)
    return result


def source_read(context, selection, auth):
    """Read original values/readiness only; never call prepare/generate overlays."""
    import numpy as np
    import pandas as pd
    from quant_research.continuity.delivery import candidate_identity
    from quant_research.core.experiment import canonical_hash
    provenance = context.origin_signal_inputs()  # Original exact override priority, no weakened gate.
    definitions = {d['item_id']: d for d in selection['definitions']}
    provider_manifest = context.read(selection['provider_manifest_ref'])
    assert len(definitions) == 7 and len(selection['cases']) == 13
    assert [(c['item_id'], c['cohort']) for c in selection['cases']] == context.EXPECTED_CASES
    catalog = read(selection['catalog_ref'])
    physical = catalog['codes']
    assert len(physical) == 51 and physical == selection['physical_execution_codes']
    # Exact C889 full-input annual proofs, not the old catalog's 16-math suffix.
    baseline_q = context.read(context.BASELINE_Q)
    pins = read(baseline_q['Public_pin_proof_ref'])
    assembly = read(pins['assembly_ref'])
    base_scopes = {}
    for cohort in ('cash_start_2025', 'cash_start_2026'):
        scopes = [s for s in assembly['scopes'] if s['cohort'] == cohort]
        assert len(scopes) == 1
        scope = scopes[0]
        proof = read(scope['proof_ref'])
        assert proof['cohort'] == cohort and proof['window'] == scope['window']
        assert proof['initial_cash'] == 50000 and proof['initial_positions'] == {}
        assert len(proof['original_math_execution_codes']) == 44
        assert len(set(proof['original_math_execution_codes'])) == 44
        assert proof['exact_full_original_input_reconstruction_and_annual_crop'] is True
        assert proof['full_original_suffix_targets_and_receipt_exact'] is True
        assert proof['remaining_prefix_time_and_504_training_guards_preserved'] is True
        assert scope['targets_ref'] == proof['base_targets_ref']
        base = pd.read_parquet(checked(proof['base_targets_ref'])).set_index('formation_date')
        base.index = pd.to_datetime(base.index)
        assert base.index.is_unique and base.index.is_monotonic_increasing
        assert list(base.columns) == proof['original_math_execution_codes']
        assert len(base) == scope['sessions'] == proof['official_sessions'] == (243 if cohort=='cash_start_2025' else 181)
        assert base.index[0].date().isoformat() == proof['window']['start']
        assert base.index[-1].date().isoformat() == proof['window']['end']
        base_scopes[cohort] = {'proof_ref': scope['proof_ref'], 'proof': proof, 'targets': base}
    inputs = {}
    for row in provenance['records']:
        key = (row['cohort'], row['field'])
        if key not in inputs:
            inputs[key] = row['effective_ref']
        else:
            assert checked(inputs[key]).resolve() == checked(row['effective_ref']).resolve()
            assert inputs[key]['sha256'] == row['effective_ref']['sha256']
    frames = {}
    for key, r in inputs.items():
        if key[1] in ('quote_ref', 'risk_returns_ref', 'observed_ref'):
            f = pd.read_parquet(checked(r))
            if key[1] != 'quote_ref':
                if 'trade_date' in f.columns:
                    f.trade_date = pd.to_datetime(f.trade_date)
                    f = f.set_index('trade_date')
                f.index = pd.to_datetime(f.index)
                assert f.index.is_unique and f.index.is_monotonic_increasing
            frames[key] = f
        else:
            checked(r)  # JSON/JSONL preserved; actual Base model/C889 input guards remain WG's responsibility.
    rows = []
    sectors = set(context.SECTORS)
    source_codes = {
        'regional_correlation': {'159919.SZ','159920.SZ'},
        'sector_close_pressure': {'159928.SZ','512170.SH'},
        'style_with_bond_core': {'159919.SZ','510500.SH','511260.SH'},
        'size_hysteresis': {'159919.SZ','510500.SH'},
        'financial_unpriced_attention': {'512800.SH','512880.SH'},
        'financial_attention': {'512800.SH','512880.SH'},
        'equity_session_repricing': {'159919.SZ','510500.SH'},
        'equity_shock_duration': {'159919.SZ','511010.SH','511260.SH'},
        'sector_downside_budget': {'159928.SZ','512170.SH'},
    }
    quote_panels = {}
    for cohort in ('cash_start_2025','cash_start_2026'):
        q = frames[(cohort,'quote_ref')].copy()
        assert len(q) and {'trade_date','ts_code','raw_amount','raw_high','raw_low','raw_close','raw_open','raw_pre_close'} <= set(q)
        q.trade_date = pd.to_datetime(q.trade_date)
        assert not q.duplicated(['trade_date','ts_code']).any()
        amounts = q.pivot(index='trade_date',columns='ts_code',values='raw_amount').sort_index()
        range_close = q.assign(value=(q.raw_high-q.raw_low)/q.raw_close).pivot(index='trade_date',columns='ts_code',values='value').sort_index()
        locations = q.assign(value=(q.raw_close-q.raw_low)/(q.raw_high-q.raw_low).clip(lower=1e-8)).pivot(index='trade_date',columns='ts_code',values='value').sort_index()
        gap = q.assign(value=np.log(q.raw_open/q.raw_pre_close)).pivot(index='trade_date',columns='ts_code',values='value').sort_index()
        intraday = q.assign(value=np.log(q.raw_close/q.raw_open)).pivot(index='trade_date',columns='ts_code',values='value').sort_index()
        quote_panels[cohort] = (q, amounts, locations, gap, intraday)
    for cell in selection['cases']:
        item, cohort = cell['item_id'], cell['cohort']
        definition = definitions[item]
        exp = definition['full_experiment']
        assert candidate_identity(exp) == definition['candidate_id'] == cell['candidate_id']
        assert canonical_hash(exp) == definition['complete_experiment_sha256_from_admitted_Source180']
        assert catalog['items'][item]['experiment'] == exp
        math_codes = definition['original_execution_codes']
        assert len(math_codes) == 44 and set(physical)-set(math_codes) == context.ZERO_COLUMNS
        proof = base_scopes[cohort]['proof']
        base = base_scopes[cohort]['targets']
        assert math_codes == proof['original_math_execution_codes']
        assert cell['window'] == proof['window']
        assert set(math_codes) <= set(base.columns)
        annual = base.loc[cell['window']['start']:cell['window']['end'], math_codes]
        assert len(annual) == (243 if cohort=='cash_start_2025' else 181)
        assert annual.index[0].date().isoformat() == cell['window']['start']
        assert annual.index[-1].date().isoformat() == cell['window']['end']
        risk_all, observed = (frames[(cohort,k)] for k in ('risk_returns_ref','observed_ref'))
        assert set(math_codes) <= set(risk_all.columns)
        q, amounts, locations, gap, intraday = quote_panels[cohort]
        for role in ('candidate','matched'):
            provider = definition['provider_roles'][role]['local_provider_record']
            frozen_provider = provider_manifest['providers'][definition['provider_roles'][role]['provider_id']]
            assert provider == frozen_provider  # Bind the exact original per-role code/kind/inner role.
            checked(provider['local_entrypoint'])
            for r in provider['local_dependencies']: checked(r)
            kind = provider['original_provider']['config']['kind']
            code_sha = provider['local_entrypoint']['sha256']
            assert code_sha == frozen_provider['original_provider']['entrypoint']['sha256']
            assert code_sha in (context.CODE242, context.CODE243, context.CODE243_OLD)
            saved = cell['roles'][role]['annual_record']
            receipt = pd.read_parquet(checked(saved['receipt_ref']))
            receipt.formation_date = pd.to_datetime(receipt.formation_date)
            assert receipt.formation_date.is_unique
            receipt = receipt.set_index('formation_date')
            assert receipt.index.equals(annual.index)
            assert 'risk_ready' in receipt
            checks = []
            for date,b in annual.iterrows():
                risk = risk_all.loc[:date].tail(63).reindex(columns=math_codes)
                needed = source_codes[kind] | set(b.index[b.gt(0)])
                seen = observed.reindex(index=risk.index,columns=sorted(needed)).fillna(False)
                ready = len(risk)==63 and np.isfinite(risk.to_numpy()).all() and seen.all().all()
                tails = {'risk': risk}
                if kind in ('financial_attention','financial_unpriced_attention'):
                    aw = amounts.loc[:date,['512800.SH','512880.SH']].tail(63)
                    tails['amounts'] = aw
                    ready = ready and len(aw)==63 and np.isfinite(aw.to_numpy()).all() and (aw.to_numpy()>0).all()
                if kind == 'sector_close_pressure':
                    lw = locations.loc[:date,['159928.SZ','512170.SH']].tail(20)
                    tails['locations'] = lw
                    ready = ready and len(lw)==20 and np.isfinite(lw.to_numpy()).all() and (lw.to_numpy()>=-1e-10).all() and (lw.to_numpy()<=1+1e-10).all()
                if kind == 'equity_session_repricing':
                    gw = gap.loc[:date,['159919.SZ','510500.SH']].tail(20)
                    iw = intraday.loc[:date,['159919.SZ','510500.SH']].tail(20)
                    tails['gap'], tails['intraday'] = gw, iw
                    ready = ready and len(gw)==len(iw)==20 and np.isfinite(gw.to_numpy()).all() and np.isfinite(iw.to_numpy()).all()
                assert bool(receipt.loc[date,'risk_ready']) == bool(ready), (item,cohort,role,str(date),'original readiness differs')
                if ready:
                    # Actual fresh observations at T; never reuse a stale 2023 tail.
                    assert all(len(t) and t.index[-1]==date for t in tails.values()), (item,cohort,role,str(date),'stale original source tail')
                if 'base_fallback' in receipt: assert bool(receipt.loc[date,'base_fallback']) == (not bool(ready))
                checks.append({'formation_date':date.date().isoformat(),'risk_rows':len(risk),
                               'source_ready':bool(ready),'original_fallback_preserved':not bool(ready)})
            rows.append({'item_id':item,'cohort':cohort,'candidate_id':cell['candidate_id'],'role':role,
                         'original_code_ref':provider['local_entrypoint'],'input_refs':{f:r for (c,f),r in inputs.items() if c==cohort},
                         'original_Base_scope_proof_ref':base_scopes[cohort]['proof_ref'],
                         'original_Base_targets_ref':proof['base_targets_ref'],
                         'ready_checks':checks,'original_receipt_ref':saved['receipt_ref'],
                         'targets_generated':False,'overlay_prepare_or_generate_called':False})
    out = Path(auth['source_output_directory']).resolve()
    assert out.is_relative_to(REPORT.resolve()) and out != REPORT.resolve() and not out.exists()
    out.mkdir(parents=True)
    result = {'schema':'AER_after24203_exact13_source_value_read_v1',
              'status':'passed_source_values_and_original_readiness_only_pending_Root_adoption',
              'author':'/root','selection_ref':auth['selection_ref'],'wrapper_ref':ref(__file__),
              'case_count':13,'role_count':26,'rows':rows,'financial_calls':0,'API_calls':0,
              'Source_changes':0,'central_research_writes':0,'PIT_or_science_certification':False}
    (out/'result.json').write_text(json.dumps(result,ensure_ascii=False,indent=2,allow_nan=False)+'\n','utf-8')
    print(json.dumps({'source_result_ref':ref(out/'result.json'),'funds':0}),flush=True)


def main(args):
    auth = read({'path':args.parent_request,'sha256':args.request_sha})
    assert auth['schema']=='Root_AER_after24203_associated_source_and_PURE_wrapper_v1'
    assert auth['author']=='/root' and auth['actual_Root_wrapper_review_and_authorization'] is True
    assert auth['status']=='authorized_bounded_source_read_or_PURE_only'
    assert auth['parent_unique_Python_window_verified'] is True and args.stage in auth['authorized_stages']
    assert auth['financial_calls_authorized'] is False and auth['Source_changes_authorized'] is False
    assert checked(auth['wrapper_ref']).resolve()==Path(__file__).resolve()
    for name,digest in TOOL_PINS.items(): assert ref(TOOLS/name)['sha256']==digest
    sys.path.insert(0,str(TOOLS))
    context = module('native_after24203_context')
    context.environment()
    selection = read(auth['selection_ref'])
    assert auth['selection_ref']['sha256']==SELECTION_SHA
    assert selection['case_count']==13 and selection['definition_count']==7
    root_ref = auth['Root_PURE_authorization_ref']
    context.approval(root_ref,'freeze_requests' if args.stage!='pure-prepare' else 'pure_prepare',selection)
    baseline = context.read(context.BASELINE_Q)
    root_auth = context.read(root_ref)
    baseline = {**baseline, 'process_guard_ref': root_auth['process_guard_ref'],
                'inspected_process_receipt_ref': root_auth['inspected_process_receipt_ref']}
    no_financial_process = context.guard(baseline)
    no_financial_process()  # Exact old guard; stale process receipt is STOP, never broadened.
    if args.stage=='source-read':
        assert not Path(auth['source_output_directory']).exists(), 'Inspect prior source result/failure; no auto retry'
        try:
            source_read(context,selection,auth)
            no_financial_process()
        except BaseException:
            # Preserve an actual data/guard failure. Never rerun old targets or weaken a source condition.
            out = Path(auth['source_output_directory']).resolve()
            assert out.is_relative_to(REPORT.resolve()) and out != REPORT.resolve()
            out.mkdir(parents=True,exist_ok=True)
            failure = out/'failure.json'
            assert not failure.exists(), 'Preserve earlier failure; no automatic repeat overwrite'
            failure.write_text(json.dumps({'status':'failed_original_source_numeric_read',
                'traceback':traceback.format_exc(),'automatic_retry':False,'financial_calls':0,
                'Source_changes':0,'central_research_writes':0},ensure_ascii=False,indent=2)+'\n','utf-8')
            raise
    else:
        proof = read(auth['actual_source_value_result_ref']); arc = read(auth['actual_source_value_archive_ref'])
        assert auth['actual_Root_source_value_review_and_adoption'] is True
        assert proof['status']=='passed_source_values_and_original_readiness_only_pending_Root_adoption'
        assert proof['selection_ref']['sha256']==SELECTION_SHA and proof['case_count']==13 and proof['role_count']==26
        assert proof['wrapper_ref']['sha256']==ref(__file__)['sha256']
        assert arc['status']=='passed'
        assert checked(arc['proof_ref']).resolve()==checked(auth['actual_source_value_result_ref']).resolve()
        assert arc['proof_ref']['sha256']==auth['actual_source_value_result_ref']['sha256']
        if args.stage=='freeze-requests':
            module('freeze_native_AER_after24203_pure').main(SimpleNamespace(
                root_authorization=root_ref['path'],root_authorization_sha256=root_ref['sha256']))
        else:
            link = auth['actual_fresh_input_link_ref']; checked(link)
            module('prepare_native_AER_after24203_pure').main(SimpleNamespace(
                fresh_input_link=link['path'],fresh_input_link_sha256=link['sha256']))
    no_financial_process()


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--parent-authorized-stage',action='store_true')
    parser.add_argument('--stage',choices=('source-read','freeze-requests','pure-prepare'))
    parser.add_argument('--parent-request');parser.add_argument('--request-sha')
    args=parser.parse_args()
    if not args.parent_authorized_stage:
        print('DEFAULT STOP: no source/PURE/account/Source/Central calls')
    else:
        assert args.stage and args.parent_request and args.request_sha
        main(args)