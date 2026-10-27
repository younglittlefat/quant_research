"""Original cumulative account/period checks at authorized NAS batch boundaries."""
import argparse
import json
from pathlib import Path
import time
from unittest.mock import patch
import statistics

from round13_all_lane_history import ReadOnlyLedger, TASKS
from round13_fixture_storage import ReadOnlyProduction
from round13_lane_recovery_batch import proof_row
from round13_native_history import full_check as original_AER_full_check, hard_rules, inputs
from round13_original_account_recovery import materialized_spec
from validate_round13_aer_preparation import read, reference, save
from quant_research.adapters import central
from quant_research.continuity import delivery, period_coverage as pc
from quant_research.core.nas_paths import resolved_nas_unc


def typed_equal(left, right):
    options = dict(sort_keys=True, ensure_ascii=False, allow_nan=False, separators=(',', ':'))
    return json.dumps(left, **options) == json.dumps(right, **options)


def current_native_row(entry, body, compact, workspace):
    """Assemble an original progress row from a pinned Src native receipt.

    This is a Root input adapter. No producer, gate, financial calculation or
    historical receipt is replaced. Saved observations must match current NI.
    """
    native = read(entry['closure_ref'])
    assert native['status'] == 'passed_original_batch_native_closure_checks'
    assert native['financial_calls'] == native['scientific_promotions'] == 0
    selected = [r for r in native['cells'] if r['cell_key'] == entry['cell_key']]
    assert len(selected) == 1 and all(entry[k] == v for k, v in selected[0].items())
    milestone = read(entry['Root_milestone_ref'])
    if milestone['schema'] == 'Root_native_AER_batch_milestone_v1':
        native_ref, computed_ref = milestone['native_closure_ref'], milestone['M_N_ref']
    elif milestone['schema'] in ('Root_native_FIRE_batch_closeout_v1',
                                  'Root_FIRE_batch_closure_milestone_v1'):
        assert milestone['author'] == '/root'
        authority = read(milestone['Root_authority_ref'])
        assert authority['author'] == '/root'
        assert authority['actual_Root_all_summaries_and_exceptions_reviewed'] is True
        assert authority['independent_reviewer'] is False
        native_ref, computed_ref = milestone['native_ref'], authority['M_N_result_ref']
    else:
        assert milestone['schema'] in ('Root_native_batch_machine_delta_milestone_v1', 'Root_native_batch_machine_milestone_v1')
        native_ref, computed_ref = milestone['original_native_delta_ref'], milestone['M_N_result_ref']
    assert native_ref == entry['closure_ref']
    assert milestone['PUBLIC_ref'] == native['PUBLIC_ref']
    computed = read(computed_ref)
    records = [r for r in computed['records'] if r['comparison_id'] == entry['comparison_id']]
    assert len(records) == 1 and records[0]['N_ref'] == entry['N_ref']
    record = records[0]
    spec = materialized_spec(compact[entry['comparison_id']], workspace)
    summary, numeric = read(record['summary_ref']), read(entry['N_ref'])
    observed = read(entry['observed_ref'])
    assert typed_equal(spec['accounts'], summary['full_role_NI'])
    assert spec['result_path'] == summary['result_ref']['path']
    assert summary['result_ref'] == record['qualification_ref']
    actual_result = reference(Path(record['qualification_ref']['path']))
    raw_deliveries = [d for d in body['deliveries'] if d.get('comparison_id') == spec['comparison_id']
                      and d['status'] == 'completed' and not d.get('economic_review_ref')]
    assert raw_deliveries and all(all(actual_result[k] == v for k,v in d['result_ref'].items())
                                  for d in raw_deliveries)
    assert spec['comparison_id'] == summary['comparison_id'] == numeric['comparison_id']
    assert observed['complete'] and not observed['errors']
    assert typed_equal(numeric['all_pairs'], observed['comparisons'])
    assert typed_equal(numeric['all_role_summaries'], observed['account_summary']['roles'])
    public = read(native['PUBLIC_ref'])
    assert public['status'] == 'passed' and read(public['archive_ref'])['status'] == 'passed'
    assert any(r['comparison_id'] == entry['comparison_id'] and r['review_ref'] == entry['review_ref']
               for r in public['bindings'])
    assert any(r.get('comparison_id') == spec['comparison_id'] and
               r.get('economic_review_ref') == entry['review_ref'] for r in body['deliveries'])
    delivery.verify_review(entry['review_ref'], spec, observed, workspace)
    row = dict(comparison_id=spec['comparison_id'], candidate_id=spec['candidate_id'],
        backtested=observed['backtested'], comparable=True, economic_review=True,
        cohorts=observed['cohorts'], period_accounts={role:dict(
            opening_cash_start=a['opening_cash_start'],
            calendar_sha256=a['periods']['continuous']['calendar_sha256'])
            for role,a in observed['period_analysis'].items()})
    return spec, row, observed


def check_current_aer(audit_index, index_ref, status_ref, root, qualify_items):
    """Run the unchanged full checker with explicit current/frozen inputs."""
    import round13_native_history as history
    from quant_research.core.experiment import canonical_hash
    workspace = Path.cwd()
    assert resolved_nas_unc(root) is not None and not root.exists()
    root.mkdir(parents=True)
    (root/'executed-cumulative-check.py').write_bytes(Path(__file__).read_bytes())
    began = time.perf_counter()
    projected = read(status_ref)
    assert projected['closure_index_ref'] == index_ref
    index = read(index_ref)
    audit = read(audit_index['trend']['audit_ref'])
    history_root = Path(audit['body_ref']['path']).parent.parents[1]
    original_inputs = history.inputs(history_root)
    frozen = original_inputs[4]
    rules = hard_rules(history_root.parent)
    production = ReadOnlyProduction()
    from quant_research.continuity import session
    ledger = ReadOnlyLedger('adaptive_etf_rotation', workspace=workspace, store=production)
    with patch.object(central,'CentralStore',lambda *a,**k:production), central.read_evidence_operation():
        state = ledger.status()
        body, revision = production.get('research_session', 'adaptive_etf_rotation/'+frozen['run_id'])
        assert canonical_hash(body) == revision
        assert state['state']['active_version'] == projected['round13']['current_technical_runtime']['Source']
        compact = {s['comparison_id']:s for s in body['comparisons']}
        assert len(compact) == len(body['comparisons'])
        # Prove append-only history before changing the Root input context.
        assert all(compact[s['comparison_id']] == s for s in frozen['comparisons'])
        current_deliveries = {canonical_hash(d) for d in body['deliveries']}
        assert all(canonical_hash(d) in current_deliveries for d in frozen['deliveries'])
        assert body['period_plan_ref'] == frozen['period_plan_ref']
        entries = [*index.get('historical_native_closures', []), *index.get('new_native_closures', [])]
        native_entries = [e for e in entries if e.get('N_ref')]
        assert len(native_entries) == projected['standing_authorization']['closed']
        current_inputs = (*original_inputs[:4], body, *original_inputs[5:])
        save(root/'current-inputs.json', dict(status_ref=status_ref, index_ref=index_ref,
            current_body_ref=save(root/'current-compact-session.json', body), session_revision=revision,
            ledger_ref=save(root/'current-ledger.json', state), frozen_body_ref=original_inputs[3]['source_body_ref'],
            historical_rows=len(entries)-len(native_entries), native_rows=len(native_entries),
            financial_calls=0, production_SQL_writes=0, hard_rules=rules))
        if qualify_items:
            assert len(qualify_items) == 2 and len(set(qualify_items)) == 2
            plan = pc.load_plan(body['period_plan_ref'],workspace,lane=body['lane'],started_at=body['started_at'])
            checks = []
            for item in qualify_items:
                matches = [e for e in native_entries if e['item'] == item and e['cohort'] == 'continuous']
                assert len(matches) == 1
                entry = matches[0]
                pairs = []
                for pair_number, order in enumerate(('AB','BA','AB')):
                    arms = {}
                    for arm in order:
                        tick = time.perf_counter()
                        if arm == 'A':
                            spec = materialized_spec(compact[entry['comparison_id']],workspace)
                            selected_body = {**body,'comparisons':[spec]}
                            observed,eligible,_ = delivery.inspect_comparison(spec,selected_body,state['state'],workspace,loaded_period_plan=plan)
                            assert eligible and observed['complete'] and not observed['errors']
                            delivery.verify_review(entry['review_ref'],spec,observed,workspace)
                        else:
                            spec,_,observed = current_native_row(entry,body,compact,workspace)
                        arms[arm] = dict(seconds=time.perf_counter()-tick,
                            observed_ref=save(root/(item+'-'+str(pair_number)+'-'+arm+'.json'),observed))
                        save(root/(item+'-'+str(pair_number)+'-'+arm+'-clock.json'),arms[arm])
                    assert typed_equal(read(arms['A']['observed_ref']), read(arms['B']['observed_ref'])), 'full typed observed fields differ'
                    pairs.append(dict(order=order,arms=arms,B_over_A=arms['B']['seconds']/arms['A']['seconds'],all_fields_exact=True))
                    if pair_number == 0 and pairs[0]['B_over_A'] <= 1.10:
                        break
                assert statistics.median(p['B_over_A'] for p in pairs) <= 1.10
                checks.append(dict(item=item,pairs=pairs,all_fields_exact=True))
            result = dict(status='passed_current_native_input_qualification',scope=qualify_items,
                checks=checks,financial_calls=0,production_SQL_writes=0,full_check_performed=False,
                wall_seconds=time.perf_counter()-began)
        else:
            original_proof_row = history.proof_row
            def current_proof_row(entry, active_body, active_compact, active_state):
                assert active_body == body
                if entry.get('N_ref'):
                    return current_native_row(entry,active_body,active_compact,workspace)
                # Old revision checks keep the actual original frozen body;
                # the unchanged reader still checks CURRENT full spec exact.
                return original_proof_row(entry,frozen,active_compact,active_state)
            full_root = root/'original-full-check'
            full_root.mkdir()
            def authoritative_inputs(selected):
                assert selected == history_root
                return current_inputs
            with patch.object(history,'inputs',authoritative_inputs), \
                 patch.object(history,'proof_row',current_proof_row):
                full_ref = original_AER_full_check(history_root,full_root,dict(previous_index_ref=index_ref,
                    cells=[],production_session_revision=revision,AER_closed=projected['lanes']['AER']['closed']))
            full = read(full_ref)
            assert full['coverage']['planned'] == 1672 and full['coverage']['completed'] == projected['lanes']['AER']['closed']
            assert not full['coverage']['errors']
            result = dict(schema='round13_original_lane_cumulative_account_and_period_check',status='passed',lane='AER',
                closed=full['coverage']['completed'],denominator=1672,current_status_ref=status_ref,index_ref=index_ref,
                original_full_check_ref=full_ref,historical_proofs_verified=len(entries)-len(native_entries),
                native_proofs_verified=len(native_entries),financial_calls=0,production_SQL_writes=0,
                wall_seconds=time.perf_counter()-began)
        after,after_revision = production.get('research_session','adaptive_etf_rotation/'+frozen['run_id'])
        assert after == body and after_revision == revision and ledger.status() == state
        assert hard_rules(history_root.parent) == rules
    result['wall_seconds_before_final_consistency'] = result['wall_seconds']
    result['wall_seconds'] = time.perf_counter()-began
    result['monotonic_finished_seconds'] = time.perf_counter()
    save(root/'cumulative-result.json',result)
    print(json.dumps(result,ensure_ascii=False),flush=True)


def check_lane(label, audit_index, index_ref, pending_ref, root,
               current_status_ref=None, qualify_items=()):
    workspace = Path.cwd()
    assert resolved_nas_unc(root) is not None and not root.exists()
    root.mkdir(parents=True)
    (root/'executed-cumulative-check.py').write_bytes(Path(__file__).read_bytes())
    started = time.perf_counter()
    index = read(index_ref)
    pending = read(pending_ref) if pending_ref else None
    expected = index['machine_verified_closure'][label]['closed']
    projected = read(current_status_ref) if current_status_ref else None
    if projected:
        assert label == 'FIRE' and pending is None
        assert projected['closure_index_ref'] == index_ref
        assert projected['lanes'][label]['closed'] == expected
    if pending and pending['lane']==label:
        assert pending['before_closed']==expected
        expected += pending['new_closed']
    if label=='AER':
        audit = read(audit_index['trend']['audit_ref'])
        audit_root = Path(audit['body_ref']['path']).parent
        history_root = audit_root.parents[1]
        _, _, _, _, body, _, _, _ = inputs(history_root)
        from quant_research.core.experiment import canonical_hash
        full_ref = original_AER_full_check(history_root, root, dict(
            previous_index_ref=index_ref,
            cells=pending['cells'] if pending and pending['lane']=='AER' else [],
            production_session_revision=canonical_hash(body), AER_closed=expected))
        raw = read(full_ref)
        assert raw['coverage']['completed']==expected and not raw['coverage']['errors']
        full_ref = save(root/'cumulative-result.json', dict(
            schema='round13_original_lane_cumulative_account_and_period_check',
            status='passed', lane=label, closed=expected,
            original_full_check_ref=full_ref, index_ref=index_ref, pending_ref=pending_ref,
            production_SQL_writes=0, financial_calls=0, wall_seconds=time.perf_counter()-started))
        print(json.dumps(read(full_ref),ensure_ascii=False),flush=True)
        return
    audit_ref = audit_index[label]['audit_ref']
    audit = read(audit_ref)
    audit_root = Path(audit['body_ref']['path']).parent
    rules = hard_rules(audit_root.parents[2])
    original = read(audit['raw_progress_ref'])
    entries = list(index.get('other_lane_native_closures', {}).get(label, []))
    if pending and pending['lane']==label:
        entries += pending['cells']
    if projected:
        fire_index = read(index['latest_lane_closure_indexes']['FIRE'])
        assert fire_index['closed'] == expected
        all_rows = fire_index['historical_native_closures']
        assert len(all_rows) == expected
        assert len({r['cell_key'] for r in all_rows}) == expected
        # Original recovered rows carry their frozen proof.  Later live
        # batches carry an immutable original native closure receipt instead.
        recovered = [r for r in all_rows if r.get('proof_ref')]
        native = [r for r in all_rows if r.get('N_ref')]
        assert len(all_rows) - len(recovered) - len(native) == audit['completed']
        original_recovered = [r for r in entries if r.get('proof_ref')]
        assert {r['cell_key'] for r in recovered} == {r['cell_key'] for r in original_recovered}
        native_entries = []
        for row in native:
            observed_path = Path(row['observed_ref']['path'])
            public_root = observed_path.parents[2]
            assert public_root.name.startswith('batch') and public_root.name.endswith('-PUBLIC')
            milestone_path = public_root.parent / (public_root.name[:-len('-PUBLIC')] + '-closeout') / 'milestone.json'
            milestone_ref = reference(milestone_path)
            milestone = read(milestone_ref)
            native_entries.append({**row, 'closure_ref':milestone['native_ref'],
                                   'Root_milestone_ref':milestone_ref})
        entries = [*recovered, *native_entries]
    assert len({r['cell_key'] for r in entries})==len(entries)
    assert len(entries)+audit['completed']==expected
    lane, run_id, denominator = TASKS[label]
    production = ReadOnlyProduction()
    with patch.object(central,'CentralStore',lambda *a,**k:production), central.read_evidence_operation():
        body, revision = production.get('research_session',lane+'/'+run_id)
        frozen = read(audit['body_ref'])
        ledger = ReadOnlyLedger(lane,workspace=workspace,store=production)
        state = ledger.status()
        compact = {s['comparison_id']:s for s in body['comparisons']}
        if projected:
            from quant_research.core.experiment import canonical_hash
            assert canonical_hash(body) == revision
            assert canonical_hash(frozen) == audit['production_session_revision']
            assert len(compact) == len(body['comparisons'])
            assert all(compact[s['comparison_id']] == s for s in frozen['comparisons'])
            current_deliveries = {canonical_hash(d) for d in body['deliveries']}
            assert all(canonical_hash(d) in current_deliveries for d in frozen['deliveries'])
            assert body['period_plan_ref'] == frozen['period_plan_ref']
            assert state['state']['active_version'] == projected['lanes']['FIRE']['Source_version']
            save(root/'current-inputs.json', dict(status_ref=current_status_ref, index_ref=index_ref,
                current_body_ref=save(root/'current-compact-session.json',body), session_revision=revision,
                ledger_ref=save(root/'current-ledger.json',state), frozen_body_ref=audit['body_ref'],
                frozen_ledger_ref=audit['ledger_ref'], baseline_rows=audit['completed'],
                historical_rows=len(recovered),native_rows=len(native_entries),
                financial_calls=0,production_SQL_writes=0,hard_rules=rules))
        else:
            assert body == frozen and revision == audit['production_session_revision']
            assert state == read(audit['ledger_ref'])
        plan = pc.load_plan(body['period_plan_ref'],workspace,lane=lane,started_at=body['started_at'])
        if qualify_items:
            assert projected and len(qualify_items) == 2 and len(set(qualify_items)) == 2
            checks = []
            for item in qualify_items:
                matches = [e for e in native_entries if e['item'] == item and e['cohort'] == 'cash_start_2024']
                assert len(matches) == 1
                entry = matches[0]
                pairs = []
                for number, order in enumerate(('AB','BA','AB')):
                    arms = {}
                    for arm in order:
                        tick = time.perf_counter()
                        if arm == 'A':
                            spec = materialized_spec(compact[entry['comparison_id']],workspace)
                            observed,eligible,_ = delivery.inspect_comparison(
                                spec,body,state['state'],workspace,loaded_period_plan=plan)
                            assert eligible and observed['complete'] and not observed['errors']
                            delivery.verify_review(entry['review_ref'],spec,observed,workspace)
                        else:
                            spec,_,observed = current_native_row(entry,body,compact,workspace)
                        arms[arm] = dict(seconds=time.perf_counter()-tick,
                            observed_ref=save(root/(item+'-'+str(number)+'-'+arm+'.json'),observed))
                        save(root/(item+'-'+str(number)+'-'+arm+'-clock.json'),arms[arm])
                    assert typed_equal(read(arms['A']['observed_ref']),read(arms['B']['observed_ref'])), 'full typed observed fields differ'
                    pairs.append(dict(order=order,arms=arms,B_over_A=arms['B']['seconds']/arms['A']['seconds'],all_fields_exact=True))
                    if number == 0 and pairs[0]['B_over_A'] <= 1.10:
                        break
                assert statistics.median(p['B_over_A'] for p in pairs) <= 1.10
                checks.append(dict(item=item,pairs=pairs,all_fields_exact=True))
            after,after_revision = production.get('research_session',lane+'/'+run_id)
            assert after == body and after_revision == revision and ledger.status() == state
            result = dict(status='passed_current_native_input_qualification',lane=label,scope=qualify_items,
                checks=checks,financial_calls=0,production_SQL_writes=0,full_check_performed=False,
                wall_seconds=time.perf_counter()-started)
            save(root/'cumulative-result.json',result)
            print(json.dumps(result,ensure_ascii=False),flush=True)
            return
        native_ids, _ = pc.load_scope(body,plan[0],workspace)
        aliases, _ = pc.definition_bindings(body,plan[0],workspace)
        windows = [dict(start=days[0],end=days[-1]) for days in pc.cohorts(plan[0]).values()]
        specs, rows, baseline = {}, {}, []
        for old in original['candidates']:
            cid = old.get('comparison_id')
            if cid not in compact or not old['comparable'] or not old['economic_review']:
                continue
            identity = compact[cid]['candidate_id']
            native = aliases.get(identity,{}).get('inventory_candidate_id',identity)
            if native not in native_ids or compact[cid]['window'] not in windows:
                continue
            spec = materialized_spec(compact[cid],workspace)
            observed, eligible, _ = delivery.inspect_comparison(spec,body,state['state'],workspace,loaded_period_plan=plan)
            assert eligible and observed['complete'] and not observed['errors']
            valid = []
            for entry in body['deliveries']:
                ref = entry.get('economic_review_ref')
                if entry.get('comparison_id')!=cid or not ref:
                    continue
                try:
                    delivery.verify_review(ref,spec,observed,workspace)
                except Exception:
                    continue
                valid.append(ref)
            assert valid
            specs[cid] = spec
            rows[cid] = dict(comparison_id=cid,candidate_id=spec['candidate_id'],
                backtested=observed['backtested'],comparable=True,economic_review=True,
                cohorts=observed['cohorts'],period_accounts={role:dict(
                    opening_cash_start=a['opening_cash_start'],
                    calendar_sha256=a['periods']['continuous']['calendar_sha256'])
                    for role,a in observed['period_analysis'].items()})
            baseline.append(dict(comparison_id=cid,valid_original_review_refs=valid))
        for number, entry in enumerate(entries,1):
            if projected and entry.get('N_ref'):
                spec,row,_ = current_native_row(entry,body,compact,workspace)
            else:
                spec,row,_ = proof_row(entry,frozen if projected else body,workspace)
                if projected:
                    assert typed_equal(spec,materialized_spec(compact[spec['comparison_id']],workspace))
            specs[spec['comparison_id']] = spec
            rows[spec['comparison_id']] = row
            if number%25==0:
                print(json.dumps(dict(lane=label,cumulative_proofs_verified=number,
                    total=len(entries),elapsed_seconds=time.perf_counter()-started)),flush=True)
        coverage,refs = pc.progress(body,list(specs.values()),list(rows.values()),workspace,loaded_plan=plan)
        coverage_ref = save(root/'original-cumulative-period-check.json',dict(coverage=coverage,source_refs=refs))
        assert coverage['planned']==denominator and coverage['completed']==expected and not coverage['errors']
        after,after_revision = production.get('research_session',lane+'/'+run_id)
        assert after==body and after_revision==revision and ledger.status()==state
    result = dict(schema='round13_original_lane_cumulative_account_and_period_check',
        status='passed',lane=label,closed=expected,denominator=denominator,
        audit_ref=audit_ref,index_ref=index_ref,pending_ref=pending_ref,
        original_cumulative_check_ref=coverage_ref,original_baseline_readers=baseline,
        historical_proofs_verified=len(entries),hard_rules=rules,
        production_SQL_writes=0,financial_calls=0,normal_samples_added=0,
        wall_seconds=time.perf_counter()-started)
    save(root/'cumulative-result.json',result)
    print(json.dumps(result,ensure_ascii=False),flush=True)


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--lane',choices=['AER',*TASKS],required=True)
    parser.add_argument('--root',type=Path,required=True)
    parser.add_argument('--index',type=Path,required=True)
    parser.add_argument('--audit-index',type=Path,required=True)
    parser.add_argument('--pending-milestone',type=Path)
    parser.add_argument('--current-status',type=Path)
    parser.add_argument('--qualify-items',nargs='*',default=[])
    args = parser.parse_args()
    if args.current_status:
        assert args.pending_milestone is None
        if args.lane == 'AER':
            check_current_aer(read(reference(args.audit_index)),reference(args.index),reference(args.current_status),args.root,args.qualify_items)
        else:
            assert args.lane == 'FIRE'
            check_lane(args.lane,read(reference(args.audit_index)),reference(args.index),None,
                       args.root,reference(args.current_status),args.qualify_items)
    else:
        assert not args.qualify_items
        check_lane(args.lane,read(reference(args.audit_index)),reference(args.index),
            reference(args.pending_milestone) if args.pending_milestone else None,args.root)
