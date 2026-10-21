"""Paired saved-evidence machine closure; no native replay or PUBLIC mutation.

Five real completed FIRE comparisons, all roles, NIs, audits and books. A uses
per-cell full-session reads/original file hashing/per-cell archives. B batches
the same verification, buffered writes, review payloads and archive readback.
This is not a timing claim about actual new research or human review.
"""
from contextlib import nullcontext
from copy import deepcopy
from pathlib import Path
from statistics import median
import argparse
import gc
import importlib.util
import json
import time

import numpy as np
import pandas as pd

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import RunStore, file_hash, read_json, write_json
from quant_research.continuity import session
from quant_research.continuity.contracts import verify_ref
from quant_research.continuity.delivery import build_review, verify_review, _review_source_refs
from quant_research.continuity.review_pack import make_review_pack
from quant_research.core.experiment import canonical_hash

P = Path(__file__).resolve().parents[1]
IDENTITY_FIELDS = {'summary_version','trial_id','comparison_id','candidate_id','comparison_sha256',
                   'report_ref','analysis','evidence_refs'}


def ref(path):
    p = Path(path).resolve(); return {'path': str(p), 'sha256': file_hash(p), 'bytes': p.stat().st_size}


def save(path, value):
    assert not Path(path).exists(), path
    write_json(path, value); return ref(path)


def original_path(reference):
    p = verify_ref(reference, P)
    assert file_hash(p) == reference['sha256']
    return Path(p)


def prepare(root, compact):
    full = session.materialize_session_body(compact, P)
    by_id = {s['comparison_id']: s for s in full['comparisons']}
    selected, seen = [], set()
    for row in reversed(compact['deliveries']):
        cid = row.get('comparison_id')
        if cid in seen or not row.get('economic_review_ref') or row.get('status') != 'completed': continue
        old = read_json(original_path(row['economic_review_ref']))
        if old.get('summary_version') != 2 or not old.get('complete'): continue
        spec = by_id[cid]
        if spec.get('kind') != 'campaign' or not spec.get('accounts'): continue
        seen.add(cid)
        observed = {k: deepcopy(v) for k,v in old.items() if k not in IDENTITY_FIELDS}
        verify_review(row['economic_review_ref'], spec, observed, P)
        source_refs = _review_source_refs(old['evidence_refs'], P)
        case_root = root/'frozen-inputs'/str(len(selected)); case_root.mkdir(parents=True)
        manifests = {r['path'].replace('\\','/').casefold(): r for r in old['account_refs']
                     if r['path'].replace('\\','/').endswith('/manifest.json')}
        unique, role_rows = {}, []
        for role, account in spec['accounts'].items():
            aid = account['account_id']; logical = Path(spec['account_root'])/'accounts'/aid/'manifest.json'
            key = str(logical).replace('\\','/').casefold()
            mref = manifests[key]
            physical = original_path(mref); manifest = read_json(physical)
            assert manifest['identity'] == account['identity'] and canonical_hash(account['identity']) == aid
            assert manifest['audit']['status'] == 'passed'
            table_refs = {name: ref(original_path({'path':str(logical.parent/meta['file']), 'sha256':meta['sha256']}))
                          for name,meta in manifest['tables'].items()}
            unique[aid] = {'identity': account['identity'], 'manifest_ref': ref(physical), 'tables': table_refs}
            numeric = {'account_summary': old['account_summary']['roles'][role],
                       'period_analysis': old.get('period_analysis', {}).get(role)}
            nref = save(case_root/('numeric-'+str(len(role_rows))+'.json'), numeric)
            role_rows.append({'role':role,'account_id':aid,'identity':account['identity'],
                              'manifest_ref':ref(physical),'numeric_ref':nref})
        selected.append({'comparison_id':cid,'spec':spec,'original_review_ref':row['economic_review_ref'],
                         'review':old,'observed':observed,'source_refs':source_refs,'unique':unique,'roles':role_rows})
        if len(selected) == 5: break
    assert len(selected) == 5, 'Five different complete real FIRE comparisons required'
    save(root/'frozen-five-cases.json', selected)
    return selected


def run(root, before_storage, compact_path, prepared_cases=None, final_validation=None):
    root = Path(root); root.mkdir(parents=True,exist_ok=False)
    compact = read_json(compact_path)
    assert compact['lane'] == 'bank_fire_cashflow'
    protocol = {'schema':'round12_saved_five_FIRE_machine_closure_AB_v1','order':['B'] if final_validation else ['AB','BA','AB'],
        'frozen_compact_body_ref':ref(compact_path),'before_storage_ref':ref(before_storage),
        'harness_ref':ref(__file__), 'reused_common_preparation_ref':ref(prepared_cases) if prepared_cases else None,
        'all_roles_and_original_books':True,'new_replays_Base_replays_and_research_PUBLIC':0,
        'A':'two full session materializations per cell; original NAS save/hash; full readback/review; per-cell archive',
        'B':'two full materializations for batch using original operation boundary; buffered NAS save/hash; same readback/review; one archive',
        'clock':'all machine closure operations, including actual NAS/MySQL archive/readback; no Root waiting or new native computation',
        'acceptance':{'paired_median_speedup_min':1.10,'every_pair_B_faster':True},
        'normal_research_baseline_samples':0,'formal_whole_research_speedup_not_claimed':True}
    if final_validation:
        protocol['final_validation_reference_ref']=ref(final_validation)
        protocol['final_validation_limit']='Original three-pair B median * 1.2; not a new normal baseline'
    save(root/'protocol.json',protocol)
    start = time.perf_counter()
    cases = read_json(prepared_cases) if prepared_cases else prepare(root, compact)
    assert len(cases)==5 and len({c['comparison_id'] for c in cases})==5
    archive_spec=importlib.util.spec_from_file_location('round12_exact_archive',
        P/'tools/research/all-lane-period-coverage-20261006/archive_exact_batch_catalog_v1.py')
    archive_module=importlib.util.module_from_spec(archive_spec);archive_spec.loader.exec_module(archive_module)
    old_spec = importlib.util.spec_from_file_location('round12_before_storage', before_storage)
    old = importlib.util.module_from_spec(old_spec); old_spec.loader.exec_module(old)
    save(root/'common-preparation-clock.json',{'wall_seconds':time.perf_counter()-start,
        'comparisons':[c['comparison_id'] for c in cases],'not_in_paired_arm_seconds':True})
    def two_reads():
        first = session.materialize_session_body(compact, P)
        second = session.materialize_session_body(compact, P)
        digest = canonical_hash(first)
        assert canonical_hash(second) == digest
        return digest
    samples = []; expected_finance = None; body_digest = None
    for pair, order in enumerate(protocol['order']):
        for arm in order:
            arm_root=root/f'pair{pair}-{arm}'; arm_root.mkdir()
            gc.collect(); store=CentralStore(); clock=time.perf_counter(); cpu=time.process_time()
            phases={}; packets=[]; every_ref=[]; full_tables=full_rows=0
            if arm == 'B':
                tick=time.perf_counter(); digest=session._workload_operation(two_reads)()
                phases['full_session_materialization']=time.perf_counter()-tick
                if body_digest is None: body_digest=digest
                assert digest==body_digest
            for i,case in enumerate(cases):
                if arm == 'A':
                    tick=time.perf_counter(); digest=two_reads()
                    phases['full_session_materialization']=phases.get('full_session_materialization',0)+time.perf_counter()-tick
                    if body_digest is None:body_digest=digest
                    assert digest==body_digest
                tick=time.perf_counter(); output=RunStore(arm_root/str(i)); refs=[]
                for aid,entry in case['unique'].items():
                    original=read_json(original_path(entry['manifest_ref']))
                    tables={name:pd.read_parquet(original_path(r)) for name,r in entry['tables'].items()}
                    writer=old.RunStore.save_account if arm=='A' else RunStore.save_account
                    writer(output,aid,tables,entry['identity'],original['audit'])
                    readback,manifest=output.load_account(aid,entry['identity'],required=True)
                    assert manifest['identity']==original['identity'] and manifest['audit']==original['audit']
                    assert set(readback)==set(tables)
                    for name,frame in tables.items():
                        empty=frame.shape==readback[name].shape==(0,0)
                        pd.testing.assert_frame_equal(frame,readback[name],check_exact=True,
                            check_column_type=False if empty else 'equiv')
                        full_tables+=1;full_rows+=len(frame)
                    folder=output.root/'accounts'/aid
                    refs += [ref(folder/'manifest.json'),*[ref(folder/m['file']) for m in manifest['tables'].values()]]
                phases['full_NI_audit_book_write_and_readback']=phases.get('full_NI_audit_book_write_and_readback',0)+time.perf_counter()-tick
                tick=time.perf_counter(); pack=make_review_pack(case['roles'])
                pref=save(output.root/'complete-review-pack.json',pack); refs.append(pref)
                original_review=case['review']
                rref=build_review(case['spec'],report_ref=original_review['report_ref'],analysis=original_review['analysis'],
                     evidence_refs=case['source_refs'],output=output.root/'proposed-PUBLIC-review.json',workspace=P,observed=case['observed'])
                verify_review(rref,case['spec'],case['observed'],P)
                proposed=read_json(rref['path'])
                expected={**original_review,'evidence_refs':case['source_refs']}
                assert proposed==expected, 'Complete original PUBLIC review payload differs'
                refs.append(ref(rref['path']))
                packets.append({'comparison_id':case['comparison_id'],'review':proposed,
                                'pack_accounts':pack['accounts'],'exceptions':pack['exceptions']})
                phases['full_typed_review_and_exceptions']=phases.get('full_typed_review_and_exceptions',0)+time.perf_counter()-tick
                every_ref+=refs
                if arm=='A':
                    tick=time.perf_counter()
                    archive_module.archive(store,refs,output.root/'independent-readback',output.root/'archive.json',
                        {'proof_ref':pref,'new_funds':0,'Source_changes':0,'engineering_only':True})
                    phases['archive_and_independent_readback']=phases.get('archive_and_independent_readback',0)+time.perf_counter()-tick
            if arm=='B':
                tick=time.perf_counter()
                with store.batch_connections():
                    payload_ref=save(arm_root/'five-review-financial-payloads.json',packets)
                    archive_module.archive(store,[*every_ref,payload_ref],arm_root/'independent-readback',arm_root/'archive.json',
                        {'proof_ref':payload_ref,'new_funds':0,'Source_changes':0,'engineering_only':True})
                phases['archive_and_independent_readback']=time.perf_counter()-tick
            financial=canonical_hash(packets)
            if expected_finance is None:expected_finance=financial
            assert financial==expected_finance
            row={'pair':pair,'arm':arm,'wall_seconds':time.perf_counter()-clock,'CPU_seconds':time.process_time()-cpu,
                 'phases':phases,'financial_payload_sha256':financial,'complete_body_sha256':body_digest,
                 'table_comparisons':full_tables,'row_comparisons':full_rows,'archive_measurements':store.measurements,
                 'financial_differences':[],'new_research_PUBLIC':0,'new_account_replays':0}
            save(root/f'pair{pair}-{arm}.json',row);samples.append(row)
            print(json.dumps(row),flush=True)
    if final_validation:
        original=read_json(final_validation)
        assert samples[0]['financial_payload_sha256']==original['samples'][0]['financial_payload_sha256']
        assert samples[0]['wall_seconds']<=original['B_median_seconds']*1.2
        result={'schema':'round12_final_snapshot_finite_validation_v1','status':'passed',
                'reference_AB_ref':ref(final_validation),'sample':samples[0],
                'correctness_passed':True,'fixed_B_threshold_passed':True,'normal_baseline_samples_added':0}
        save(root/'result.json',result)
        print(json.dumps({'status':'passed_final_snapshot','wall_seconds':samples[0]['wall_seconds']}),flush=True)
        return
    ratios=[next(s['wall_seconds'] for s in samples if s['pair']==i and s['arm']=='A')/
            next(s['wall_seconds'] for s in samples if s['pair']==i and s['arm']=='B') for i in range(3)]
    av=[s['wall_seconds'] for s in samples if s['arm']=='A'];bv=[s['wall_seconds'] for s in samples if s['arm']=='B']
    result={'schema':'round12_saved_machine_closure_AB_result_v1','status':'passed_correctness',
        'A_median_seconds':median(av),'B_median_seconds':median(bv),'A_p90_seconds':float(np.quantile(av,.9)),
        'B_p90_seconds':float(np.quantile(bv,.9)),'paired_ratios':ratios,'paired_median_ratio':median(ratios),
        'performance_passed':median(ratios)>=1.10 and min(ratios)>1,'samples':samples,
        'all_NIs_audits_books_and_PUBLIC_financial_payloads_exact':True,'normal_research_baseline_samples':0,
        'formal_whole_research_speedup':None,'new_research_PUBLIC':0,'new_native_cells':0}
    save(root/'result.json',result); print(json.dumps({k:v for k,v in result.items() if k!='samples'}),flush=True)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--out',type=Path,required=True);p.add_argument('--before-storage',type=Path,required=True)
    p.add_argument('--compact',type=Path,required=True);p.add_argument('--prepared-cases',type=Path)
    p.add_argument('--final-validation',type=Path)
    a=p.parse_args();run(a.out,a.before_storage,a.compact,a.prepared_cases,a.final_validation)
