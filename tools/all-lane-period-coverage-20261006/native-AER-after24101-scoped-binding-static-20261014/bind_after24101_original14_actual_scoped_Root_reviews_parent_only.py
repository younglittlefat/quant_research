"""UNEXECUTED. Root-only PUBLIC economic binding of actual after24101 books.
Default STOP. Exact first or actually reviewed original remaining13 subset.
No financial/target/provider preparation, no generated Agent/Root judgment.
"""
from pathlib import Path
import argparse
import hashlib
import importlib.util
import json
import os
import sys
import time
import traceback

P=Path('D:/git/quant-research-period-coverage-20261006'); B='all-lane-period-coverage-20261006'
H=P/'tools/research'/B; O=P/'artifacts'/B
FIRST=('AER241-02','cash_start_2025')
SELECTION_SHA='f49fa0302b8acbec99660928c857378e511e5c9755733c37884e9845fd6dc195'
MONEY_NAME='native-AER-after24101-original-period-Source180-v3-20261013'
READ_NAME='native-AER-after24101-original-book-read-Source180-v3-20261013'
CONTEXT_SHA='989cd3e78913ab7d20cc41b902b3c395e5bb0be78d13bbe84568e4266064a98c'

def ref(path):
    path=Path(path).resolve(); raw=path.read_bytes()
    return {'path':str(path),'sha256':hashlib.sha256(raw).hexdigest(),'bytes':len(raw)}
def checked(r):
    assert type(r) is dict and set(r) in ({'path','sha256'},{'path','sha256','bytes'})
    a=ref(r['path']); assert a['sha256']==r['sha256']
    assert 'bytes' not in r or type(r['bytes']) is int and a['bytes']==r['bytes']
    return Path(a['path'])
def read(r): return json.loads(checked(r).read_text('utf-8-sig'))
def same(a,b): assert checked(a)==checked(b) and a['sha256']==b['sha256']
def archived(r,a):
    value,arc=read(r),read(a); assert arc['status']=='passed'; same(arc['proof_ref'],r); return value

def main(args):
    assert Path.cwd().resolve()==P.resolve() and Path(os.environ['PYTHONPATH']).resolve()==(P/'src').resolve()
    assert Path(sys.executable).resolve()==Path('D:/miniconda3/envs/backtesting/python.exe').resolve() and not sys.flags.optimize
    ar={'path':str(Path(args.parent_request).resolve()),'sha256':args.request_sha}; auth=read(ar)
    assert auth['schema']=='AER_after24101_original14_Root_scoped_review_binding_request_v1' and auth['author']=='/root'
    assert auth['mode']==args.mode and args.mode in ('first','reviewed')
    for flag in ('Root_bind_authorized','Parentactualread','Root_unique_Python_window_verified'):
        assert auth[flag] is True,flag
    assert auth['financial_calls_authorized'] is False and auth['Source_changes_authorized'] is False and auth['target_generation_authorized'] is False
    assert checked(auth['helper_ref'])==Path(__file__).resolve()
    for field in ('context_ref','PUBLIC_binding_library_ref','archive_helper_ref','checkpoint_helper_ref'):
        checked(auth[field])
    assert auth['context_ref']['sha256']==CONTEXT_SHA
    assert checked(auth['PUBLIC_binding_library_ref'])==(H/'bind_adopted_period_reviews.py').resolve()
    assert checked(auth['archive_helper_ref'])==(H/'archive_c112_and_adopt_c113.py').resolve()
    assert checked(auth['checkpoint_helper_ref'])==(H/'verify_native_AER_json_checkpoint_20261013.py').resolve()
    gp=checked(auth['actual_process_guard_ref']); gr=checked(auth['actual_process_guard_receipt_ref'])
    gs=importlib.util.spec_from_file_location('_Root_AER_after24101_binding_guard',gp); guard=importlib.util.module_from_spec(gs); gs.loader.exec_module(guard)
    assert Path(guard.RECEIPT).resolve()==gr and guard.SHA==auth['actual_process_guard_receipt_ref']['sha256']; guard.no_financial_process()
    assert auth['selection_ref']['sha256']==SELECTION_SHA; selection=read(auth['selection_ref'])
    assert selection['case_count']==len(selection['cases'])==14 and selection['definition_count']==len(selection['definitions'])==7
    cases={(c['item_id'],c['cohort']):c for c in selection['cases']}; definitions={d['candidate_id']:d for d in selection['definitions']}
    remaining_keys=[(c['item_id'],c['cohort']) for c in selection['cases'] if (c['item_id'],c['cohort'])!=FIRST]
    assert len(remaining_keys)==13 and len(set(remaining_keys))==13
    decisions=auth['rows']; assert decisions and len({(z['item'],z['cohort']) for z in decisions})==len(decisions)
    if args.mode=='first': assert len(decisions)==1 and (decisions[0]['item'],decisions[0]['cohort'])==FIRST
    else: assert len(decisions)<=13 and all((z['item'],z['cohort'])!=FIRST for z in decisions)
    if args.mode=='reviewed':
        chosen_indices=[remaining_keys.index((z['item'],z['cohort'])) for z in decisions]
        assert chosen_indices==sorted(chosen_indices)
    for z in decisions:
        assert (z['item'],z['cohort']) in cases
        assert z['Root_actual_Agent_economic_claims_and_changed_execution_boundaries_read'] is True
        assert isinstance(z['Root_actual_scope'],str) and z['Root_actual_scope'].strip()
        assert isinstance(z['Root_judgment'],str) and z['Root_judgment'].strip()
        assert isinstance(z['expected_Agent_author'],str) and z['expected_Agent_author'].startswith('/root/')
    sys.path.insert(0,str(H))
    import quant_research
    assert Path(quant_research.__file__).resolve().is_relative_to(P/'src')
    from quant_research.adapters.central import CentralStore
    from quant_research.adapters.storage import write_json
    from quant_research.continuity import session
    from quant_research.continuity.central_ledger import MySQLResearchLedger
    from quant_research.continuity.delivery import inspect_comparison,ANALYSIS_FIELDS,candidate_identity
    from quant_research.continuity.contracts import canonical_hash,runtime_identity,environment_identity
    from quant_research.runner import code_identity
    from verify_native_AER_json_checkpoint_20261013 import checkpoint
    from archive_c112_and_adopt_c113 import archive
    from bind_adopted_period_reviews import bind
    store=CentralStore(); ledger=MySQLResearchLedger('adaptive_etf_rotation',workspace=P,store=store)
    status=ledger.status(); state=status['state']; assert state['active_version']==180 and ledger._preflight(state)['status']=='passed'
    body,_,revision=session.load_session(ledger,state=state)
    assert body['run_id']=='research-period-aer-20261006' and body['started_at']=='2026-10-07T01:12:05.456614+00:00'
    assert body['status']=='active' and body['scope']=='historical_supplement'
    assert 'only quant_research original native definitions' in body['round_scope']
    assert not state.get('lease') and not state.get('pending') and not body.get('pending')
    assert not any(t['status'] in ('planned','running','retryable') for t in state['trials'].values())
    assert type(revision) is str and len(revision)==64 and checkpoint(status,body,revision)==auth['freshCP']
    assert runtime_identity()==state['versions'][180]['runtime'] and len(runtime_identity())==71
    assert environment_identity()==state['versions'][180]['environment']
    current={s['comparison_id']:s for s in body['comparisons']}
    if args.mode=='reviewed':
        first=archived(auth['first_actual_binding_result_ref'],auth['first_actual_binding_archive_ref'])
        assert first['status']=='passed' and first['actual_reviewed_comparisons']==1 and len(first['bindings'])==1
        f=first['bindings'][0]; assert (f['item'],f['cohort'])==FIRST
        fs=current[f['comparison_id']]; assert fs['candidate_id']==cases[FIRST]['candidate_id'] and fs['window']==cases[FIRST]['window']
        assert any(d.get('comparison_id')==f['comparison_id'] and d.get('status')=='completed' and d.get('economic_review_ref')==f['review_ref'] for d in body['deliveries'])
        fr=read(f['review_ref']); same(fr['report_ref'],auth['first_actual_Agent_report_ref'])
        assert auth['first_actual_Agent_proof_ref'] in fr['evidence_refs']; checked(auth['first_actual_Agent_proof_ref'])
    tag=auth['tag']; assert tag.isalnum() and tag.startswith('native20261014AERafter24101')
    out=Path(store.archive_root)/'quant_research/working'/B/tag; assert not out.exists(); out.mkdir()
    committed=False; tick=time.perf_counter()
    try:
        rows=[]; evidence=[ar,ref(__file__),auth['selection_ref'],auth['context_ref'],auth['PUBLIC_binding_library_ref'],auth['actual_process_guard_ref'],auth['actual_process_guard_receipt_ref']]
        for z in decisions:
            item,cohort=z['item'],z['cohort']; chosen=cases[(item,cohort)]; cid=chosen['candidate_id']
            assert cid==z['candidate_id'] and chosen['window']==z['window'] and candidate_identity(definitions[cid]['full_experiment'])==cid
            ml=read(z['money_link_ref']); money=archived(ml['result_ref'],ml['archive_ref'])
            nl=read(z['numeric_link_ref']); numeric=archived(nl['result_ref'],nl['archive_ref'])
            nas=Path(store.archive_root)/'quant_research/working'/B
            assert checked(ml['result_ref'])==(nas/MONEY_NAME/item/cohort/'result.json').resolve()
            assert checked(nl['result_ref'])==(nas/READ_NAME/item/cohort/'result.json').resolve()
            assert money['status']=='machine_material_complete_STOP_FOR_actual_agent_economic_review' and money['Source_version']==180
            assert money['actual_agent_reviews']==money['new_periods_officially_completed']==0 and money['automatic_next_job'] is False
            assert {t['kind'] for t in money['archives']}=={'raw','material'} and all(t['full_SHA_passed'] is True for t in money['archives'])
            assert money['current_code']==code_identity() and money['current_runtime']==runtime_identity()
            assert numeric['status']=='passed_saved_original_books_numerical_material_PENDING_actual_agent_read' and numeric['Source_version']==180
            same(numeric['machine_link_ref'],z['money_link_ref']); same(numeric['summary_ref'],money['summary_ref'])
            assert numeric['financial_calls']==numeric['actual_agent_reviews']==numeric['research_ledger_writes']==numeric['Source_changes']==0
            assert numeric['actual_agent_review_complete'] is False and numeric['six_field_review_generated'] is False
            assert numeric['full_numeric_cash_NAV_orders_quantity_prices_fees_rights_ADV_bridges_passed'] is True
            same(z['operation_request_ref'],numeric['operation_request_ref'])
            op=read(z['operation_request_ref'])
            assert op['schema']=='Root_AER_after24101_explicit_original14_operation_v1'
            assert op['author']=='/root' and op['status']=='accepted_actual_guard_v12_explicit_original14_operation'
            assert op['operation_authorized'] is True and op['actual_Root_full_source_and_guard_receipt_read'] is True
            assert op['Source_version']==180 and op['Source_changes_authorized'] is False and op['financial_calls_authorized'] is True
            same(op['selection_ref'],auth['selection_ref'])
            assert op['run_id']==body['run_id'] and op['started_at']==body['started_at']
            assert op['original_case_order']==[[c['item_id'],c['cohort']] for c in selection['cases']]
            same(numeric['operation_process_guard_ref'],op['operation_process_guard_ref'])
            same(numeric['operation_process_receipt_ref'],op['operation_process_receipt_ref'])
            assert len(op['v3_tool_refs'])==5 and auth['context_ref'] in op['v3_tool_refs']
            assert {checked(q).name for q in op['v3_tool_refs']}=={'native_after24101_money_context.py','freeze_native_AER_after24101_one_money.py','execute_native_AER_after24101_Source180.py','read_native_AER_after24101_Source180_original_books.py','run_native_AER_after24101_remaining13_money_numeric.py'}
            for q in [*op['v3_tool_refs'],op['original_financial_authorization_ref']]: checked(q)
            if (item,cohort)==FIRST:
                assert op['phase']=='first_only'
                assert set(op['authorized_operation_modes'])=={'freeze_one','money_one','saved_books_read'}
            else:
                assert op['phase']=='rest13_after_first_actual_economic_binding'
                assert set(op['authorized_operation_modes'])=={'freeze_one','money_one','saved_books_read','remaining13_batch'}
            same(money['operation_request_ref'],z['operation_request_ref'])
            for obj in (money,numeric):
                assert (obj['item'],obj['cohort'],obj['candidate_id'],obj['window'])==(item,cohort,cid,chosen['window'])
                assert obj['comparison_id']==z['comparison_id']
            ar6,rr,pr,cr=[z[k] for k in ('analysis_ref','review_ref','Agent_proof_ref','read_index_ref')]
            six,proof,index=read(ar6),read(pr),read(cr); checked(rr)
            assert checked(rr).suffix=='.md' and checked(rr).read_text('utf-8-sig').strip()
            assert set(six)==set(ANALYSIS_FIELDS) and all(isinstance(v,str) and v.strip() for v in six.values())
            assert proof['schema']=='actual_agent_economic_review_v1' and proof['author']==z['expected_Agent_author']
            assert proof['status']=='actual_saved_original_books_review_complete_PENDING_Root_PUBLIC_binding' and proof['actual_agent_review_complete'] is True
            assert proof['Root_adoption_written'] is False and proof['PUBLIC_binding_written'] is False
            for key in ('Python','API','financial_calls','Central_calls','Source_changes','NAS_writes'): assert proof[key]==0
            assert proof['scientific_promotion'] is False and proof['deployment_allowed'] is False and proof['production_change'] is False
            assert (proof['item'],proof['cohort'],proof['candidate_id'],proof['window'],proof['Source_version'],proof['initial_cash'])==(item,cohort,cid,chosen['window'],180,50000)
            assert proof['comparison_id']==z['comparison_id'] and (proof['reviewed_unique_accounts'],proof['reviewed_roles'],proof['reviewed_pairs'])==(9,12,9)
            same(proof['report_ref'],rr); same(proof['read_index_ref'],cr)
            assert proof['six_fields']==['original_hypothesis_and_incremental_mechanism','implementation_unique_accounts_and_capital','return_risk_controls_and_contributions','monthly_original_stages_year_and_rolling_boundaries','rights_execution_units_source_and_capacity','scientific_events_power_and_disposition']
            assert index['schema']=='actual_agent_saved_books_read_index_v1' and index['author']==proof['author'] and index['all_reviewed_scope_pages_closed'] is True
            assert (index['candidate_id'],index['cohort'],index['comparison_id'])==(cid,cohort,z['comparison_id'])
            scope=index['reviewed_scope']; assert (scope['unique_NI'],scope['economic_roles'],scope['pairs'],scope['seven_tables_each'],scope['raw_table_payload_fullSHA_reads'])==(9,12,9,7,63)
            assert scope['canonical_NI_by_Agent'] is False and scope['Parquet_decoded_by_Agent'] is False
            assert scope['monthly_rows']==proof['reviewed_months'] and scope['original_period_rows']==proof['reviewed_original_period_rows']
            for r in [*proof['evidence_refs'],*index['primary_refs']]: checked(r)
            for required in (ml['result_ref'],ml['archive_ref'],nl['result_ref'],nl['archive_ref']):
                assert any(checked(r)==checked(required) and r['sha256']==required['sha256'] for r in index['primary_refs'])
            assoc=read(z['analysis_association_ref']); files=read(z['Agent_files_ref'])
            assert assoc['schema']=='actual_agent_analysis_contract_association_v2' and assoc['author']==proof['author']
            assert assoc['status']=='actual_review_six_PUBLIC_fields_present_PENDING_Root_adoption_binding' and assoc['actual_agent_review_complete'] is True
            assert (assoc['item'],assoc['cohort'],assoc['candidate_id'])==(item,cohort,cid)
            assert assoc['actual_PUBLIC_ANALYSIS_FIELDS']==list(ANALYSIS_FIELDS) and assoc['all_original_review_bytes_retained'] is True
            assert assoc['economic_values_recomputed'] is False and assoc['Root_adoption'] is False and assoc['PUBLIC_binding'] is False
            assert assoc['period_completion_added']==0 and assoc['scientific_promotion'] is False and assoc['production_change'] is False
            for key in ('Python','research_CLI','API','Source','Central','funds','NAS_write'): assert assoc[key]==0
            same(assoc['analysis_ref'],ar6); same(assoc['original_report_ref'],rr); same(assoc['original_proof_ref'],pr)
            same(assoc['original_read_index_ref'],cr); same(assoc['original_refs_manifest_ref'],z['Agent_files_ref'])
            assert checked(assoc['PUBLIC_contract_source_ref'])==(P/'src/quant_research/continuity/delivery.py').resolve()
            assert files['schema']=='actual_agent_review_files_v1' and type(files['files']) is list and files['files']
            Agent_complete_refs=[*files['files'],z['Agent_files_ref'],ar6,z['analysis_association_ref']]
            assert len({str(checked(r)) for r in Agent_complete_refs})==len(Agent_complete_refs)
            for required in (rr,pr,cr,index['identity_and_scope_ref']):
                assert any(checked(r)==checked(required) and r['sha256']==required['sha256'] for r in files['files'])
            root=archived(z['Root_hand_adoption_ref'],z['Root_hand_adoption_archive_ref'])
            assert root['schema']=='native_AER_after24101_Root_scoped_economic_adoption_v1' and root['author']=='/root'
            assert root['status']=='passed_actual_Agent_key_claims_and_execution_boundary_read_PENDING_PUBLIC_binding'
            assert (root['item'],root['cohort'],root['candidate_id'],root['window'],root['comparison_id'],root['Source_version'],root['initial_cash'])==(item,cohort,cid,chosen['window'],z['comparison_id'],180,50000)
            for flag in ('actual_Root_Agent_economic_claims_and_changed_execution_boundaries_read','actual_Root_machine_NI_raw_tables_science_and_archive_proof_reviewed'): assert root[flag] is True
            numeric_archive=read(nl['archive_ref']); readback_count=numeric_archive['files']
            assert type(readback_count) is int and readback_count>0
            assert (root['machine_verified_unique_accounts'],root['machine_verified_roles'],root['machine_verified_pairs'],root['machine_verified_original_raw_table_count'])==(9,12,9,63)
            assert type(root['independent_NAS_readback_count']) is int and root['independent_NAS_readback_count']==readback_count
            same(root['actual_operation_request_ref'],z['operation_request_ref'])
            same(root['actual_operation_process_guard_ref'],numeric['operation_process_guard_ref'])
            same(root['actual_operation_process_receipt_ref'],numeric['operation_process_receipt_ref'])
            assert root['machine_verified_monthly_rows']==scope['monthly_rows'] and root['machine_verified_original_period_rows']==scope['original_period_rows']
            assert root['machine_verified_fixed_stage_rows']==scope['fixed_stage_rows']
            assert numeric_archive['status']=='passed'; same(numeric_archive['proof_ref'],nl['result_ref'])
            assert (root['original_period_scope_ref']['path'],root['original_period_scope_ref']['sha256'])==(index['period_projection_ref']['path'],index['period_projection_ref']['sha256'])
            checked(root['original_period_scope_ref'])
            assert root['Root_raw_Parquet_all_rows_hand_recomputed'] is False and root['PUBLIC_binding_written'] is False
            assert root['financial_calls_authorized_by_this_adoption'] is False and root['financial_calls']==root['Source_changes']==root['new_completed_periods']==0
            assert root['scientific_promotion'] is False and root['deployment_allowed'] is False and root['production_change'] is False
            assert root['Root_actual_scope']==z['Root_actual_scope'] and root['Root_judgment']==z['Root_judgment']
            for key,r in (('Agent_report_ref',rr),('Agent_proof_ref',pr),('Agent_read_index_ref',cr),('Agent_files_ref',z['Agent_files_ref']),('actual_Agent_analysis_ref',ar6),('actual_Agent_analysis_association_ref',z['analysis_association_ref']),('actual_numeric_result_ref',nl['result_ref']),('actual_numeric_archive_ref',nl['archive_ref'])): same(root[key],r)
            assert sorted([ref(checked(r)) for r in root['all_actual_Agent_file_refs']],key=canonical_hash)==sorted([ref(checked(r)) for r in Agent_complete_refs],key=canonical_hash)
            ni=read(index['identity_and_scope_ref']); assert len(ni['NI_records'])==len(numeric['unique_accounts'])==9
            assert {a['account_id']:a['full_original_identity'] for a in ni['NI_records']}=={aid:a['identity'] for aid,a in numeric['unique_accounts'].items()}
            rawrefs=[]
            for a in ni['NI_records']:
                identity=a['full_original_identity']; manifest=read(a['manifest_ref'])
                assert manifest['identity']==identity and manifest['audit']['status']==manifest['audit']['sources']['status']=='passed'
                identity_fields=a['identity_matched_manifest_all_fields']
                if type(identity_fields) is bool:
                    assert identity_fields is True
                else:
                    assert type(identity_fields) is list and sorted(identity_fields)==sorted(identity)
                assert canonical_hash(identity)==a['account_id'] and identity['initial_cash']==50000 and identity['account_window']==chosen['window'] and identity['withdrawal'] is False
                assert len(manifest['tables'])==len(a['table_metadata'])==7
                same(a['manifest_ref'],numeric['unique_accounts'][a['account_id']]['manifest_ref'])
                tables=[t['actual_raw_ref'] for t in a['table_metadata']]
                assert sorted([ref(checked(t)) for t in tables],key=canonical_hash)==sorted([ref(checked(t)) for t in numeric['unique_accounts'][a['account_id']]['raw_seven_table_refs']],key=canonical_hash)
                for t in a['table_metadata']:
                    descriptor=manifest['tables'][t['table']]; assert t['manifest_descriptor']==descriptor
                    assert (t['rows'],t['columns'])==(descriptor['rows'],descriptor['columns'])
                    assert checked(t['actual_raw_ref'])==(checked(a['manifest_ref']).parent/descriptor['file']).resolve() and t['actual_raw_ref']['sha256']==descriptor['sha256']
                rawrefs.extend(tables); evidence.extend([a['manifest_ref'],*tables])
            assert len(rawrefs)==len({str(checked(t)) for t in rawrefs})==63
            evidence.extend([*Agent_complete_refs,*proof['evidence_refs'],*index['primary_refs'],index['identity_and_scope_ref'],root['Root_independent_saved_books_read_ref'],z['Root_hand_adoption_ref'],z['Root_hand_adoption_archive_ref']])
            summary=read(numeric['summary_ref']); oldspec=read(summary['comparison_spec_ref']); observed=read(summary['observed_ref'])
            spec=current[z['comparison_id']]; assert spec==oldspec
            if 'exact_spec_pairs' in ni:
                assert ni['exact_spec_pairs']==spec['pairs']
            else:
                # Either sealed index layout still requires the complete role map;
                # all nine actual pairs remain compared to PUBLIC observed below.
                assert set(ni)=={'NI_records','role_to_account','NI_count',
                    'tables_per_NI','total_table_refs','Agent_recomputed_canonical_NI'}
                assert (ni['NI_count'],ni['tables_per_NI'],ni['total_table_refs'])==(9,7,63)
                assert ni['Agent_recomputed_canonical_NI'] is False
                assert ni['role_to_account']==numeric['role_to_account']=={
                    role:account['account_id'] for role,account in spec['accounts'].items()}
            # The current materialized spec order is the PUBLIC verification order.
            assert spec['candidate_id']==cid and spec['window']==chosen['window'] and spec['initial_cash']==50000 and len(spec['accounts'])==12 and len(spec['pairs'])==9
            assert len({a['account_id'] for a in spec['accounts'].values()})==9 and {r:a['account_id'] for r,a in spec['accounts'].items()}==numeric['role_to_account']
            for row in spec['accounts'].values(): assert row['identity']==numeric['unique_accounts'][row['account_id']]['identity']
            assert summary['complete'] is True and summary['eligible'] is True and observed['complete'] is True and not observed['errors']
            if 'errors' in summary: assert summary['errors']==observed['errors']
            assert (summary['item'],summary['cohort'],summary['comparison_id'])==(item,cohort,z['comparison_id'])
            stages=read(numeric['original_fixed_market_stages_ref'])
            assert stages['full_original_role_stages']=={r:{k:v for k,v in p['periods'].items() if k.startswith('regime_')} for r,p in observed['period_analysis'].items()}
            assert len(numeric['all_pairs'])==9 and len(numeric['role_to_account'])==12 and len(numeric['all_role_summaries'])==12
            assert numeric['all_pairs']==observed['comparisons'] and numeric['all_role_summaries']==observed['account_summary']['roles']
            participation=read(summary['original_role_participation_ref']); assert participation==numeric['original_participation'] and len(participation)==6 and all(p['status']=='passed' for p in participation.values())
            assert not any(d.get('comparison_id')==spec['comparison_id'] and d.get('economic_review_ref') and d['status']=='completed' for d in body['deliveries'])
            fresh,eligible,_=inspect_comparison(spec,body,state,P); assert eligible and fresh['complete'] and not fresh['errors']
            assert {k:v for k,v in fresh.items() if k!='account_refs'}=={k:v for k,v in observed.items() if k!='account_refs'}
            assert len(fresh['account_refs'])==len(observed['account_refs'])==96
            assert sorted(fresh['account_refs'],key=canonical_hash)==sorted(observed['account_refs'],key=canonical_hash)
            leaf=out/item/cohort; leaf.mkdir(parents=True); fp,sp=leaf/'fresh-observed.json',leaf/'adopted-summary.json'
            write_json(fp,fresh); write_json(sp,{**summary,'errors':fresh['errors'],'observed_ref':ref(fp),'original_observed_ref':summary['observed_ref']})
            rowev=[ar,ar6,rr,pr,cr,z['analysis_association_ref'],z['Agent_files_ref'],z['Root_hand_adoption_ref'],z['Root_hand_adoption_archive_ref'],z['money_link_ref'],*ml.values(),z['numeric_link_ref'],*nl.values(),numeric['summary_ref'],summary['result_ref'],summary['comparison_spec_ref'],summary['observed_ref'],summary['original_role_participation_ref'],numeric['original_fixed_market_stages_ref'],ref(fp),*[a['numeric_ref'] for a in numeric['unique_accounts'].values()]]
            rowev.extend(z['associated_evidence_refs'])
            rowev.extend([z['operation_request_ref'],numeric['operation_process_guard_ref'],numeric['operation_process_receipt_ref'],*op['v3_tool_refs']])
            for r in rowev: checked(r)
            rows.append({'item':item,'cohort':cohort,'comparison_id':spec['comparison_id'],'role_account_ids':numeric['role_to_account'],
                'summary_ref':ref(sp),'analysis_ref':ar6,'review_ref':rr,'evidence_refs':rowev})
            evidence.extend([ref(sp),*rowev])
        adoption=out/'adoption.json'
        write_json(adoption,{'status':'passed','author':'/root','lane':body['lane'],'run_id':body['run_id'],'exact_full_checkpoint':checkpoint(status,body,revision),
            'binding_rows':rows,'actual_Root_economic_read':True,'actual_Root_authored_six_fields':False,'actual_subagent_authored_six_fields':True,
            'parent_explicitly_adopts_after_actual_read':True,'original_Root_hand_read_request_ref':ar,'actual_Root_row_scopes_and_judgments':decisions,
            'financial_calls':0,'Source_changes':0,'scientific_promotion':False,'whole_history_complete':False})
        aa=out/'adoption-archive.json'; archive(store,[ref(adoption),*evidence],Path(store.archive_root)/'quant_research/period_readbacks'/B/(tag+'-adoption'),aa,{'proof_ref':session.reference(adoption),'actual_Root_reviews':len(rows),'new_funds':0})
        guard.no_financial_process(); now=ledger.status(); nb,_,nr=session.load_session(ledger,state=now['state'])
        assert checkpoint(now,nb,nr)==checkpoint(status,body,revision)
        bind(lane=body['lane'],run_id=body['run_id'],tag=tag,adoption_path=str(adoption),archive_path=str(aa)); committed=True
        bp,ba=O/(tag+'-complete-actual-binding/result.json'),O/(tag+'-complete-binding-archive.json'); bound=archived(session.reference(bp),session.reference(ba))
        assert bound['status']=='passed' and bound['actual_reviewed_comparisons']==len(rows) and len(bound['bindings'])==len(rows)
        assert [(b['item'],b['cohort'],b['comparison_id']) for b in bound['bindings']]==[(r['item'],r['cohort'],r['comparison_id']) for r in rows]
        assert all(b['roles']==12 and b['pairs']==9 for b in bound['bindings'])
        after=ledger.status(); ab,_,av=session.load_session(ledger,state=after['state'])
        assert after==status and {k:v for k,v in ab.items() if k!='deliveries'}=={k:v for k,v in body.items() if k!='deliveries'}
        assert ab['deliveries'][:-len(rows)]==body['deliveries'] and len(ab['deliveries'])==len(body['deliveries'])+len(rows)
        assert [d['economic_review_ref'] for d in ab['deliveries'][-len(rows):]]==[b['review_ref'] for b in bound['bindings']]
        result=out/'result.json'; write_json(result,{'status':'passed','bindings':bound['bindings'],'actual_reviewed_comparisons':len(rows),'completed_added':len(rows),
            'binding_result_ref':session.reference(bp),'binding_archive_ref':session.reference(ba),'adoption_ref':ref(adoption),'adoption_archive_ref':ref(aa),
            'original_Root_hand_read_request_ref':ar,'mode':args.mode,'Source_version':180,'financial_calls':0,'Source_changes':0,
            'scientific_promotion':False,'rest13_automatically_started':False,'whole_history_complete':False})
        archive(store,[ref(result),ref(adoption),ref(aa),session.reference(bp),session.reference(ba),*evidence],Path(store.archive_root)/'quant_research/period_readbacks'/B/tag,out/'archive.json',{'proof_ref':session.reference(result),'completed_added':len(rows),'new_funds':0})
        print(json.dumps({'result_ref':ref(result),'archive_ref':ref(out/'archive.json'),'completed_added':len(rows),'financial_calls':0}),flush=True)
    except BaseException:
        write_json(out/'failure.json',{'traceback':traceback.format_exc(),'binding_returned':committed,'inspect_actual_Central_before_next_attempt':True,'automatic_retry':False,'financial_calls':0}); raise

if __name__=='__main__':
    ap=argparse.ArgumentParser(); ap.add_argument('--Root-bind-reviewed',action='store_true'); ap.add_argument('--mode',choices=('first','reviewed')); ap.add_argument('--parent-request'); ap.add_argument('--request-sha'); args=ap.parse_args()
    if not args.Root_bind_reviewed: print('DEFAULT STOP: no imports/PUBLIC/Central/funds/Source calls')
    else:
        assert args.mode and args.parent_request and args.request_sha; main(args)
