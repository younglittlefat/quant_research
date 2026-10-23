"""Read-only native-history reconciliation; no financial execution or PUBLIC.

Batch policy comes from Round13 section 17.  The frozen account/review readers
remain the authority; this tool only selects, checks and projects their receipts.
"""
import argparse
from collections import Counter
from contextlib import contextmanager
from copy import deepcopy
from datetime import datetime
import json
import os
from pathlib import Path
import statistics
import subprocess
import sys
import time
from unittest.mock import patch

from validate_round13_aer_preparation import read, reference, save
from quant_research.continuity import period_coverage as pc
from quant_research.continuity.contracts import verify_ref
from quant_research.core.experiment import canonical_hash


WORKSPACE = Path.cwd()
STATUS = WORKSPACE / 'reports/native-period-status.json'


def resolved(ref):
    """Resolve an original logical ref through the existing archive API."""
    return json.loads(verify_ref(ref, WORKSPACE).read_bytes())


def key(row):
    return row['candidate_id'] + '/' + row['cohort']


def inputs(root):
    original = read(reference(root / 'native-period-status.json'))
    last = read(original['round13']['latest_native_history_batch_ref'])
    raw = read(last['raw_period_check_ref'])
    queue = read(reference(root.parent / 'source191-active-native-queue-readonly-attempt01/result.json'))
    body = read(queue['source_body_ref'])
    plan = pc.load_plan(body['period_plan_ref'], WORKSPACE, lane=body['lane'], started_at=body['started_at'])
    ids, _ = pc.load_scope(body, plan[0], WORKSPACE)
    aliases, _ = pc.definition_bindings(body, plan[0], WORKSPACE)
    assert len(ids) == 209 and raw['coverage']['planned'] == 1672
    assert raw['coverage']['completed'] == 902 and not raw['coverage']['errors']
    return original, last, raw, queue, body, plan, ids, aliases


def classify(root):
    started = time.perf_counter()
    old, last, raw, queue, body, plan, ids, aliases = inputs(root)
    # Queue absence alone never proves that a comparison was not run.
    windows = pc.cohorts(plan[0])
    registered = {}
    names = {}
    for spec in body['comparisons']:
        cid = aliases.get(spec['candidate_id'], {}).get('inventory_candidate_id', spec['candidate_id'])
        if cid not in ids:
            continue
        names[cid] = spec['item_id']
        matched = [c for c, days in windows.items() if spec['window'] == dict(start=days[0], end=days[-1])]
        assert len(matched) == 1
        registered.setdefault(cid + '/' + matched[0], []).append(spec)
    queued = {}
    for row in queue['queue']:
        assert row['candidate_id'] in ids
        for cohort in row['cohorts']:
            queued.setdefault(row['candidate_id'] + '/' + cohort, []).append(row)
    rows = []
    for missing in raw['coverage']['missing_cohorts']:
        cell = {**missing, 'cell_key': key(missing), 'item': names.get(missing['candidate_id'])}
        candidates = queued.get(cell['cell_key'], [])
        ready = [r for r in candidates if r['completed_delivery_present']]
        if ready:
            cell.update(classification='NAS_recoverable', queue_row=ready[0],
                        evidence='Original completed delivery; closure requires full original NAS/account/review readback')
        elif cell['cell_key'] not in registered:
            cell.update(classification='requires_new_M', evidence='No registered comparison for this native definition and exact frozen cohort in Source191; not merely absent from the queue')
        else:
            specs = registered[cell['cell_key']]
            deliveries = [d for d in body['deliveries'] if d.get('comparison_id') in {s['comparison_id'] for s in specs}]
            blocked = [d for d in deliveries if d['status'] == 'blocked']
            assert blocked, ('Registered incomplete cell requires original failure evidence', cell)
            failures = []
            for delivery in blocked:
                document = resolved(delivery['result_ref'])
                failures.append(dict(delivery=delivery, failure=document))
            cell.update(classification='evidence_blocked', original_failure_evidence=failures,
                        evidence='Original blocked delivery, incomplete accounts/review; retained in denominator, not permanent impossibility')
        assert missing['candidate_id'] in ids
        rows.append(cell)
    assert len(rows) == len({r['cell_key'] for r in rows}) == 770
    counts = dict(Counter(r['classification'] for r in rows))
    counts['outside_native_scope'] = 0
    assert sum(counts.values()) == 770
    # Use only the latest comparable historical readback workload, not new-M time.
    medians = []
    for number in range(63, 68):
        m = read(reference(root.parent / f'source191-native-history-batch{number:02}-coverage/milestone.json'))
        medians.append(m['readback_median_seconds'])
    pending = read(reference(root.parent / 'source191-native-history-batch68-coverage/milestone.json'))
    assert pending['old_certified_closed'] == 902 and pending['new_native_closed'] == 10
    pending_keys = {r['cell_key'] for r in pending['cells']}
    ready_keys = {r['cell_key'] for r in rows if r['classification'] == 'NAS_recoverable'}
    assert pending_keys <= ready_keys
    median = statistics.median(medians)
    estimate = dict(
        NAS_recoverable_count=counts.get('NAS_recoverable', 0), already_read_back_pending=10,
        remaining_readbacks=counts.get('NAS_recoverable', 0)-10,
        historical_readback_seconds_per_cell=median, measured_batch_medians=medians,
        NAS_readback_machine_seconds_scenario=(counts.get('NAS_recoverable', 0)-10)*median,
        scope='Planning scenario from last five 9-NI batch medians; excludes Root sampling, incremental checks and pauses; larger NI and continuous accounts may cost more',
        new_M_count=counts.get('requires_new_M', 0), new_M_total_seconds=None,
        new_M_reference_n=3, new_M_reference_median_seconds=old['normal_cell_timing_summary']['median_whole_seconds'],
        new_M_reference_scope='Three 2024 9-NI Source190 cells only; not a calibrated rate for 2020, continuous or special NI; no all-AER ETA',
        blocked_count=counts.get('evidence_blocked', 0), blocked_resolution_seconds=None,
        all_AER_elapsed_estimate_seconds=None)
    result = dict(schema='native_AER_remaining_classification', status='classified_original_scope_and_registered_comparisons',
                  before_closed=902, remaining=770, denominator=1672, counts=counts,
                  cohort_counts={c: dict(Counter(r['classification'] for r in rows if r['cohort']==c)) for c in windows},
                  source_body_ref=queue['source_body_ref'], original_coverage_ref=last['raw_period_check_ref'],
                  rows=rows, estimate=estimate, production_SQL_writes=0, financial_calls=0,
                  wall_seconds=time.perf_counter()-started, code_ref=reference(__file__))
    ref = save(root / 'AER-770-classification.json', result)
    print(json.dumps(dict(counts=counts, estimate=estimate, wall_seconds=result['wall_seconds'], ref=ref), ensure_ascii=False), flush=True)


def hard_rules(base):
    financial = read(reference(base / 'financial-source-check.json'))
    assert len(financial['files']) == 38
    for row in financial['files']:
        assert reference(row['path'])['sha256'] == row['baseline_sha256']
    strict = subprocess.check_output(['git', 'diff', '--name-only',
        'b310e3fbae4d8c0ec8080b510f850d7ad50ba761', '--', 'tools/research'], text=True)
    assert not strict.strip()
    assert (WORKSPACE/'AGENTS.md').stat().st_size <= 16384
    return dict(financial_SHA_exact=38, strict_tools_research_changes=0,
                tools_research_new_scripts=0, AGENTS_bytes=(WORKSPACE/'AGENTS.md').stat().st_size)


def original_source_preflight(batch,body,comparison_ids):
    """Check original source prerequisites before any account restoration.

    This never substitutes a path or registers an object. Missing old evidence
    stops here for an explicit original-byte archive repair.
    """
    from quant_research.adapters import central
    from quant_research.continuity import delivery
    from round13_fixture_storage import ReadOnlyProduction
    started=time.perf_counter();production=ReadOnlyProduction();refs={};reviews=[];failures=[]
    with patch.object(central,'CentralStore',lambda *a,**k:production),central.read_evidence_operation():
        for d in body['deliveries']:
            ref=d.get('economic_review_ref')
            if d.get('comparison_id') not in comparison_ids or not ref: continue
            review=resolved(ref);reviews.append(ref)
            for source in review['evidence_refs']:
                if Path(source['path']).suffix.lower()=='.py':
                    refs[(source['path'],source['sha256'])]=source
        for source in refs.values():
            try:
                for actual in delivery._review_source_refs([source],WORKSPACE):
                    verify_ref(actual,WORKSPACE)
            except Exception as exc:
                failures.append(dict(original_ref=source,error=str(exc)))
    proof=save(batch/'original-review-source-preflight.json',dict(
        schema='original_review_python_source_preflight',original_review_refs=reviews,
        unique_path_SHA_sources=len(refs),failures=failures,original_refs_rewritten=0,
        production_SQL_writes=0,financial_calls=0,wall_seconds=time.perf_counter()-started))
    assert not failures, ('Original source archive prerequisite STOP before accounts',proof)
    return proof


def original_execution_preflight(batch, body, comparison_ids, classification):
    """Apply the unchanged cross-cohort signature check before restoration."""
    baseline_ref = classification.get('execution_signature_preflight_ref')
    if baseline_ref is None:
        return None
    started = time.perf_counter()
    baseline = read(baseline_ref)
    assert baseline['original_signature_function_ref'] == reference(pc.__file__)
    assert baseline['production_session_revision'] == canonical_hash(body)
    plan = pc.load_plan(body['period_plan_ref'], WORKSPACE,
                        lane=body['lane'], started_at=body['started_at'])
    aliases, _ = pc.definition_bindings(body, plan[0], WORKSPACE)
    windows = pc.cohorts(plan[0])
    expected = {r['candidate_id']: r for r in baseline['native_signatures']}
    rows, failures = [], []
    from quant_research.continuity import session
    from quant_research.adapters import central
    from round13_fixture_storage import ReadOnlyProduction
    production = ReadOnlyProduction()
    with patch.object(central, 'CentralStore', lambda *a, **k: production), central.read_evidence_operation():
        for compact in body['comparisons']:
            if compact['comparison_id'] not in comparison_ids:
                continue
            spec = deepcopy(compact)
            if 'accounts_digest' in spec:
                spec = {**{k:v for k,v in spec.items() if k!='accounts_digest'},
                        'accounts': session._workload_accounts(spec, WORKSPACE)}
            cid = aliases.get(spec['candidate_id'], {}).get('inventory_candidate_id', spec['candidate_id'])
            matched = [c for c,d in windows.items() if spec['window']==dict(start=d[0],end=d[-1])]
            assert len(matched) == 1
            signature, _ = pc._period_execution_signature(body, spec, windows[matched[0]], WORKSPACE)
            row = dict(candidate_id=cid, comparison_id=spec['comparison_id'],
                       item=spec['item_id'], cohort=matched[0], signature=signature)
            prior = expected.setdefault(cid, row)
            rows.append(row)
            if signature != prior['signature']:
                failures.append(dict(previous=prior, current=row))
    assert {r['comparison_id'] for r in rows} == comparison_ids
    proof = save(batch/'original-cross-cohort-execution-preflight.json', dict(
        baseline_ref=baseline_ref, original_signature_function_ref=reference(pc.__file__),
        rows=rows, failures=failures, financial_calls=0, production_SQL_writes=0,
        wall_seconds=time.perf_counter()-started))
    assert not failures, ('Original execution identity STOP before account restoration', proof)
    return proof


def proof_row(entry, body, compact, ledger_state):
    from quant_research.continuity import delivery, session
    proof_ref = entry.get('readback_ref')
    if proof_ref is None:
        # The first accepted cell predates the index's explicit readback_ref.
        # Use the frozen full certifier's existing sibling-result resolution;
        # do not rewrite that historical index entry or its original reference.
        proof_ref = reference(Path(entry['closure_ref']['path']).with_name('result.json'))
    proof = read(proof_ref)
    spec = read(proof['original_spec_ref'])
    obs = read(proof['observed_ref'])
    current = deepcopy(compact[spec['comparison_id']])
    if 'accounts_digest' in current:
        current = {**{k:v for k,v in current.items() if k!='accounts_digest'},
                   'accounts':session._workload_accounts(current, WORKSPACE)}
    assert current == spec and spec['comparison_id'] == entry['comparison_id']
    assert proof['status'] == 'passed_one_historical_comparison_original_readers'
    assert obs['complete'] and not obs['errors']
    assert all(proof[k] == 0 for k in ('production_SQL_writes','new_financial_calls','new_PUBLIC_calls','normal_samples_added'))
    ni = len({a['account_id'] for a in spec['accounts'].values()})
    assert proof['prepared_original_NI'] == ni and proof['prepared_files'] == 8*ni
    assert proof['role_count'] == len(spec['accounts'])
    assert proof['production_session_revision'] == canonical_hash(body)
    originals = []
    for ref in proof['valid_original_review_refs']:
        delivery.verify_review(ref, spec, obs, WORKSPACE)
        originals.append(dict(declared_ref=ref, analysis=resolved(ref)['analysis']))
    assert originals
    row = dict(comparison_id=spec['comparison_id'],candidate_id=spec['candidate_id'],
        backtested=obs['backtested'],comparable=True,economic_review=True,cohorts=obs['cohorts'],
        period_accounts={role:dict(opening_cash_start=a['opening_cash_start'],
            calendar_sha256=a['periods']['continuous']['calendar_sha256'])
            for role,a in obs['period_analysis'].items()})
    restriction = spec['accounts']['candidate']['identity'].get('implementation_check', {}).get('historical_absence')
    if restriction:
        assert restriction['original_requirement_passed'] is False
        assert restriction['admission']['deployment_allowed'] is False
        assert restriction['admission']['status'] == 'descriptive_supplement_only'
    detail = dict(cell_key=entry['cell_key'],item=entry['item'],cohort=entry['cohort'],
        original_NI=ni,roles=len(spec['accounts']),original_spec_ref=proof['original_spec_ref'],
        observed_ref=proof['observed_ref'],originals=originals,
        comparisons=obs['comparisons'],historical_absence=restriction)
    return spec, row, detail


def run_batch(root, number):
    """Sequential frozen readers, then the public checker on this delta only."""
    assert not subprocess.check_output(['git','status','--porcelain'], text=True).strip()
    started = time.perf_counter()
    base = root.parent
    # The unchanged frozen reader resolves this prerequisite via root.parent.
    # Keep its cell output directories directly below the original NAS base.
    scope_summary=read(reference(base/'review-mainline-steering-20261022/global-AER-progress-machine-summary.json'))
    read(scope_summary['original_cli_result_ref'])
    state_ref = reference(STATUS)
    state = read(state_ref)
    index = read(state['closure_index_ref'])
    credited = {r['cell_key'] for r in index['historical_native_closures']}
    assert len(credited) == len(index['historical_native_closures'])
    classification = read(state['AER_remaining_classification']['classified_ref'])
    ready = {r['cell_key'] for r in classification['rows'] if r['classification']=='NAS_recoverable'} - credited
    batch = root / f'batch-{number:02}'
    batch.mkdir(exist_ok=False)
    # A versioned projection's logical path changes every batch; freeze its
    # exact bytes and bind that immutable snapshot as the later read input.
    (batch/'status-before.json').write_bytes(STATUS.read_bytes())
    assert reference(batch/'status-before.json')['sha256']==state_ref['sha256']
    code_path = batch/'executed-history-reconciliation.py'
    code_path.write_bytes(Path(__file__).read_bytes())
    hard_rules(base)
    queue = read(reference(base/'source191-active-native-queue-readonly-attempt01/result.json'))
    old_pending = read(reference(base/'source191-native-history-batch68-coverage/milestone.json'))
    reusable=list(old_pending['cells'])
    reuse_manifest=root/'verified-uncredited-receipts.json'
    if reuse_manifest.exists():
        receipt=read(reference(reuse_manifest))
        assert receipt['schema']=='verified_uncredited_original_readback_receipts'
        assert receipt['production_SQL_writes']==receipt['new_financial_calls']==0
        reusable+=receipt['cells']
    pending_ref = state['execution'].get('pending_raw_batch_ref')
    if pending_ref:
        receipt = read(pending_ref)
        assert receipt['schema'] == 'verified_uncredited_original_readback_receipts'
        assert receipt['production_SQL_writes'] == receipt['new_financial_calls'] == 0
        reusable += receipt['cells']
    reused = [deepcopy(e) for e in reusable if e['cell_key'] in ready]
    selected, seen = [], set()
    for e in reused:
        assert e['cell_key'] not in seen
        selected.append(e); seen.add(e['cell_key'])
    fresh = []
    for row in queue['queue']:
        assert len(row['cohorts']) == 1
        cell_key = row['candidate_id']+'/'+row['cohorts'][0]
        if cell_key in ready and cell_key not in seen:
            seen.add(cell_key); fresh.append(row)
        if len(fresh)+len(selected) == min(50,len(ready)):
            break
    assert len(fresh)+len(selected) == min(50,len(ready)) > 0
    body=read(queue['source_body_ref'])
    preflight=original_source_preflight(batch,body,{r['comparison_id'] for r in fresh+selected})
    execution_preflight = original_execution_preflight(
        batch, body, {r['comparison_id'] for r in fresh+selected}, classification)
    save(batch/'dispatch.json',dict(status_before_ref=state_ref,closure_index_before_ref=state['closure_index_ref'],
        code_ref=reference(code_path),new_queue=fresh,reused=reused,
        source_preflight_ref=preflight, execution_preflight_ref=execution_preflight,
        selected_count=len(fresh)+len(reused),production_writes=0,financial_calls=0,
        started_at=datetime.now().astimezone().isoformat(),python=sys.executable,
        python_version=sys.version,environment={k:os.environ.get(k) for k in
            ('PYTHONPATH','PYTHONHASHSEED','OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS')}))
    template_path = base/'source191-A19701-native-original-NAS-readback-attempt01/executed-native-original-readback-owner.py'
    template = template_path.read_text(encoding='utf-8')
    import re
    literal = re.findall(r"(?m)^    wanted='([^']+)'", template)
    assert len(literal)==1 and template.count(literal[0])==1
    for row in fresh:
        cohort=row['cohorts'][0]; cell_key=row['candidate_id']+'/'+cohort
        directory=base/(f"source191-native-{row['item']}-{cohort.replace('_','-')}-history-fifty-batch{number:02}")
        directory.mkdir(exist_ok=False)
        owner=directory/'executed-native-original-readback-owner.py'
        owner.write_text(template.replace(literal[0],row['comparison_id']),encoding='utf-8')
        env={**os.environ,'TEMP':str(directory),'TMP':str(directory)}
        with (directory/'owner.stdout.log').open('xb') as log:
            result=subprocess.run([sys.executable,'-u','-B',str(owner)],stdout=log,stderr=subprocess.STDOUT,env=env)
        assert result.returncode==0, ('Original readback STOP; no automatic retry',directory,result.returncode)
        proof=read(reference(directory/'result.json'))
        pre_ref=reference(directory/'frozen-native-scope-before-restore.json'); pre=read(pre_ref)
        assert pre['candidate_id']==row['candidate_id'] and pre['cohort']==cohort
        selected.append(dict(item=row['item'],comparison_id=row['comparison_id'],candidate_id=row['candidate_id'],
            cohort=cohort,cell_key=cell_key,scope_before_restore_ref=pre_ref,
            readback_ref=reference(directory/'result.json'),seconds=proof['wall_seconds'],
            original_missing_proof_ref=pre['original_missing_proof_ref'],normal_sample=False,
            original_NI=proof['prepared_original_NI'],original_files=proof['prepared_files']))
        print(json.dumps(dict(batch=number,readback_ready=len(selected),selected_total=min(50,len(ready)),
            item=row['item'],cohort=cohort,NI=proof['prepared_original_NI'],seconds=proof['wall_seconds'])),flush=True)
    save(batch/'selected-cells.json',selected)
    certify_batch(root,batch,state_ref,selected,started)


def certify_batch(root,batch,state_ref,selected,started):
    from quant_research.adapters import central
    from quant_research.continuity import central_ledger
    from round13_fixture_storage import ReadOnlyProduction
    state=read(state_ref);index=read(state['closure_index_ref'])
    credited={r['cell_key'] for r in index['historical_native_closures']}
    old,last,raw,queue,frozen,_,_,_=inputs(root)
    initial_missing={key(r) for r in raw['coverage']['missing_cohorts']}
    assert len(selected)==len({e['cell_key'] for e in selected})
    assert all(e['cell_key'] not in credited and e['cell_key'] in initial_missing for e in selected)
    class Ledger(central_ledger.MySQLResearchLedger):
        @contextmanager
        def _transaction(self):
            with self.store.connection() as conn,conn.cursor() as cur: yield cur
        def _save(self,*a,**k):
            raise AssertionError('History reconciliation cannot write production')
    production=ReadOnlyProduction()
    with patch.object(central,'CentralStore',lambda *a,**k:production),central.read_evidence_operation():
        body,revision=production.get('research_session','adaptive_etf_rotation/research-period-aer-20261006')
        assert body==frozen and canonical_hash(body)==revision
        ledger=Ledger('adaptive_etf_rotation',workspace=WORKSPACE,store=production)
        ledger_state=ledger.status()['state'];assert ledger_state['active_version']==191
        plan=pc.load_plan(body['period_plan_ref'],WORKSPACE,lane=body['lane'],started_at=body['started_at'])
        compact={s['comparison_id']:s for s in body['comparisons']}
        specs=[];rows=[];details=[]
        for e in selected:
            spec,row,detail=proof_row(e,body,compact,ledger_state)
            specs.append(spec);rows.append(row);details.append(detail)
        check_started=time.perf_counter()
        coverage,refs=pc.progress(body,specs,rows,WORKSPACE,loaded_plan=plan)
        check_seconds=time.perf_counter()-check_started
        assert coverage['planned']==1672 and coverage['completed']==len(selected) and not coverage['errors']
        missing={key(r) for r in coverage['missing_cohorts']}
        assert all(e['cell_key'] not in missing for e in selected)
        raw_ref=save(batch/'original-public-period-check-new-cells-only.json',dict(coverage=coverage,source_refs=refs,wall_seconds=check_seconds))
        details_ref=save(batch/'all-new-cells-original-review-checks.json',dict(rows=details,production_SQL_writes=0,Root_full_review_all=False))
        special=[d for d in details if d['historical_absence']]
        sample_one=special[0] if special else max(details,key=lambda d:d['original_NI'])
        sample_two=next((d for d in reversed(details) if d['cell_key']!=sample_one['cell_key']),None)
        samples=[sample_one]+([sample_two] if sample_two else [])
        sample_ref=save(batch/'Root-full-samples.json',dict(selection='Original restriction if present else highest NI, plus last distinct cell',rows=samples))
        after,after_revision=production.get('research_session','adaptive_etf_rotation/research-period-aer-20261006')
        assert after==body and after_revision==revision and reference(STATUS)==state_ref
    classification = read(state['AER_remaining_classification']['classified_ref'])
    ready = {r['cell_key'] for r in classification['rows'] if r['classification']=='NAS_recoverable'}-credited
    assert {r['cell_key'] for r in selected} <= ready
    final_NAS = {r['cell_key'] for r in selected} == ready
    snapshot=reference(batch/'status-before.json') if (batch/'status-before.json').exists() else state_ref
    assert snapshot['sha256']==state_ref['sha256'] and snapshot['bytes']==state_ref['bytes']
    milestone=dict(schema='native_history_fifty_cell_incremental_milestone',status='passed_original_public_checker_new_cells_only',
        previous_status_ref=snapshot,current_projection_before_ref=state_ref,
        previous_index_ref=state['closure_index_ref'],production_session_revision=revision,
        cells=selected,old_closed=state['machine_verified_closure']['AER']['closed'],new_closed=len(selected),
        AER_closed=state['machine_verified_closure']['AER']['closed']+len(selected),
        AER_remaining=state['machine_verified_closure']['AER']['remaining']-len(selected),
        raw_incremental_check_ref=raw_ref,all_new_original_reviews_ref=details_ref,Root_samples_ref=sample_ref,
        new_descriptive_limited=len(special),readback_median_seconds=statistics.median(e['seconds'] for e in selected),
        original_incremental_check_seconds=check_seconds,elapsed_to_Root_review_seconds=time.perf_counter()-started,
        new_financial_calls=0,new_PUBLIC=0,normal_samples_added=0,production_SQL_writes=0,
        full_recheck_due=(state['execution']['batches_since_full_check']+1>=10 or final_NAS),
        NAS_phase_complete=final_NAS,code_ref=reference(batch/'executed-history-reconciliation.py'))
    save(batch/'milestone.json',milestone)
    print(json.dumps({k:v for k,v in milestone.items() if k not in ('cells',)},ensure_ascii=False),flush=True)


def full_check(root, batch, milestone):
    """Original full checker, at the authorized ten-batch/NAS boundary only."""
    from quant_research.adapters import central
    from quant_research.continuity import central_ledger, session, delivery
    from round13_fixture_storage import ReadOnlyProduction
    started=time.perf_counter()
    old,last,raw,queue,frozen,_,_,_=inputs(root)
    index=read(milestone['previous_index_ref'])
    entries=index['historical_native_closures']+milestone['cells']
    class Ledger(central_ledger.MySQLResearchLedger):
        @contextmanager
        def _transaction(self):
            with self.store.connection() as conn,conn.cursor() as cur: yield cur
        def _save(self,*a,**k): raise AssertionError('Full progress is read only')
    production=ReadOnlyProduction()
    with patch.object(central,'CentralStore',lambda *a,**k:production),central.read_evidence_operation():
        body,revision=production.get('research_session','adaptive_etf_rotation/research-period-aer-20261006')
        assert body==frozen and revision==milestone['production_session_revision']
        state=Ledger('adaptive_etf_rotation',workspace=WORKSPACE,store=production).status()['state']
        plan=pc.load_plan(body['period_plan_ref'],WORKSPACE,lane=body['lane'],started_at=body['started_at'])
        ids,_=pc.load_scope(body,plan[0],WORKSPACE);aliases,_=pc.definition_bindings(body,plan[0],WORKSPACE)
        compact={s['comparison_id']:s for s in body['comparisons']}
        specs={};rows={}
        def spec(cid):
            if cid not in specs:
                s=deepcopy(compact[cid])
                if 'accounts_digest' in s:
                    s={**{k:v for k,v in s.items() if k!='accounts_digest'},'accounts':session._workload_accounts(s,WORKSPACE)}
                specs[cid]=s
            return specs[cid]
        summary=read(reference(root.parent/'review-mainline-steering-20261022/global-AER-progress-machine-summary.json'))
        baseline=read(summary['original_cli_result_ref'])
        for row in baseline['candidates']:
            cid=row.get('comparison_id')
            if cid not in compact or not row['comparable'] or not row['economic_review']: continue
            sid=compact[cid]['candidate_id'];native=aliases.get(sid,{}).get('inventory_candidate_id',sid)
            if native in ids: rows[cid]=deepcopy(row);spec(cid)
        for position, entry in enumerate(entries, 1):
            s,row,_=proof_row(entry,body,compact,state)
            specs[s['comparison_id']]=s;rows[s['comparison_id']]=row
            if position % 50 == 0:
                print(json.dumps(dict(full_original_proof_receipts_verified=position,
                    total=len(entries), elapsed_seconds=time.perf_counter()-started)), flush=True)
        for entry in old['round13']['normal_cells']:
            closure=read(entry['closure_ref']);cid=closure['comparison_id'];s=spec(cid)
            assert closure['all_original_accounts_and_financial_fields_verified'] and not closure['financial_differences']
            observed,eligible,_=delivery.inspect_comparison(s,body,state,WORKSPACE)
            assert eligible and observed['complete'] and not observed['errors']
            valid=[]
            for d in body['deliveries']:
                if d.get('comparison_id')!=cid or not d.get('economic_review_ref'): continue
                try: delivery.verify_review(d['economic_review_ref'],s,observed,WORKSPACE);valid.append(d['economic_review_ref'])
                except Exception: pass
            assert valid
            rows[cid]=dict(comparison_id=cid,candidate_id=s['candidate_id'],backtested=observed['backtested'],
                comparable=True,economic_review=True,cohorts=observed['cohorts'],period_accounts={role:dict(
                    opening_cash_start=a['opening_cash_start'],calendar_sha256=a['periods']['continuous']['calendar_sha256'])
                    for role,a in observed['period_analysis'].items()})
        coverage,refs=pc.progress(body,list(specs.values()),list(rows.values()),WORKSPACE,loaded_plan=plan)
        assert coverage['planned']==1672 and coverage['completed']==milestone['AER_closed'] and not coverage['errors']
        after,rev=production.get('research_session','adaptive_etf_rotation/research-period-aer-20261006')
        assert after==body and rev==revision
    return save(batch/'full-original-native-progress-check.json',dict(coverage=coverage,source_refs=refs,
        wall_seconds=time.perf_counter()-started,production_SQL_writes=0,original_history_count=len(entries)))


def adopt(root,number,review_path):
    batch=root/f'batch-{number:02}'
    adoption_code=batch/'executed-projection-adoption.py'
    if not adoption_code.exists():
        adoption_code.write_bytes(Path(__file__).read_bytes())
    assert reference(adoption_code)['sha256']==reference(__file__)['sha256']
    m_ref=reference(batch/'milestone.json');m=read(m_ref)
    review=read(reference(review_path));samples=read(m['Root_samples_ref'])['rows']
    assert review['author']=='/root' and review['milestone_ref']==m_ref
    assert {r['cell_key'] for r in review['samples']}=={r['cell_key'] for r in samples}
    assert len(review['samples']) in (1,2)
    fields={'cohort_capital','mechanism_execution','Base_and_controls','PnL_risk_cost','scientific_limits','decision'}
    assert all(set(r['analysis'])==fields and all(isinstance(v,str) and v.strip() for v in r['analysis'].values()) for r in review['samples'])
    expected_projection=m.get('current_projection_before_ref',m['previous_status_ref'])
    assert reference(STATUS)==expected_projection
    s=read(m['previous_status_ref']);index=read(m['previous_index_ref'])
    old_keys={r['cell_key'] for r in index['historical_native_closures']}
    assert not old_keys & {r['cell_key'] for r in m['cells']}
    checks=hard_rules(root.parent)
    full_ref=full_check(root,batch,m) if m['full_recheck_due'] else None
    assert reference(STATUS)==expected_projection
    (batch/'status-before-adoption.json').write_bytes(STATUS.read_bytes())
    details=read(m['all_new_original_reviews_ref'])['rows']
    restricted={d['cell_key'] for d in details if d['historical_absence']}
    for cell in m['cells']:
        cell['closure_ref']=m_ref
        if cell['cell_key'] in restricted: cell['descriptive_only_original_requirement_unmet']=True
        index['historical_native_closures'].append(cell)
    index['machine_verified_closure']['AER'].update(closed=m['AER_closed'],remaining=m['AER_remaining'],delta_proof_ref=m_ref)
    index['latest_batch_ref']=m_ref
    index_ref=save(batch/'closure-index.json',index)
    s['closure_index_ref']=index_ref
    s['machine_verified_closure']['AER'].update(closed=m['AER_closed'],remaining=m['AER_remaining'],delta_proof_ref=m_ref)
    s['lanes']['AER'].update(confirmed=m['AER_closed'],closed=m['AER_closed'],remaining=m['AER_remaining'])
    s['round13']['latest_native_history_batch_ref']=m_ref
    s['execution']['pending_verified_not_credited']=0
    s['execution'].pop('pending_raw_batch_ref',None)
    s['execution']['batches_since_full_check']=0 if full_ref else s['execution']['batches_since_full_check']+1
    s['execution']['fifty_cell_batches_completed']=s['execution'].get('fifty_cell_batches_completed',0)+1
    if full_ref: s['execution']['last_full_check_ref']=full_ref
    s['qualification']['descriptive_limited_closed']+=len(restricted)
    s['AER_remaining_classification']['NAS_recoverable']-=m['new_closed']
    s['AER_remaining_classification'].pop('baseline_closed',None)
    s['AER_remaining_classification'].pop('baseline_remaining',None)
    s['AER_remaining_classification']['as_of_AER_closed']=m['AER_closed']
    s['AER_remaining_classification']['estimate_limits']='NAS scenario excludes Root/checks and reused receipts. New M 335.62h assumes all420 equal three old annual9NI cells;204 continuous and other models uncalibrated; blocked ETA unknown.'
    s['round13']['next_action']='Round13 section18: finish AER NAS; FIRE/trend/stocks original audits and NAS first; merged continuation, first5/prep, five-cell closeout and bounded pipeline trial'
    classification=read(s['AER_remaining_classification']['classified_ref'])
    s['AER_remaining_classification']['NAS_readback_machine_seconds_scenario']=(
        s['AER_remaining_classification']['NAS_recoverable']*classification['estimate']['historical_readback_seconds_per_cell'])
    assert sum(s['AER_remaining_classification'][k] for k in ('NAS_recoverable','requires_new_M','outside_native_scope','evidence_blocked'))==m['AER_remaining']
    assert s['confirmed']==s['machine_verified_closure']['global_closed'] is None
    assert s['remaining']==s['machine_verified_closure']['global_remaining'] is None
    s['last_updated_at']=datetime.now().astimezone().isoformat()
    s['last_milestone']=f"History 50-cell batch{number:02}: AER{m['AER_closed']}/1672; Root fully sampled {len(samples)}; no new finance or qualification"
    dispatch=read(reference(batch/'dispatch.json'))
    closed_at=datetime.now().astimezone()
    batch_wall=(closed_at-datetime.fromisoformat(dispatch['started_at'])).total_seconds()
    timing_ref=save(batch/'batch-elapsed-through-projection.json',dict(
        dispatch_started_at=dispatch['started_at'],closed_at=closed_at.isoformat(),
        elapsed_wall_seconds=batch_wall,machine_through_Root_ready_seconds=m['elapsed_to_Root_review_seconds'],
        Root_wait_and_adoption_residual_seconds=batch_wall-m['elapsed_to_Root_review_seconds'],
        residual_scope='Wall clock across processes; dispatch timestamp follows input preparation; not a financial whole-cell clock',
        fresh_original_readbacks=len(dispatch['new_queue']),reused_successful_readbacks=len(dispatch['reused']),
        original_backtest_whole_cell_time=None))
    s['latest_history_batch_metrics']=dict(closed=m['new_closed'],fresh_readbacks=len(dispatch['new_queue']),
        reused=len(dispatch['reused']),readback_median_seconds=m['readback_median_seconds'],
        incremental_check_seconds=m['original_incremental_check_seconds'],machine_seconds=m['elapsed_to_Root_review_seconds'],
        through_projection_seconds=batch_wall,normal_sample=False)
    failure=root/'batch-01/dispatch-layout-diagnosis.json'
    if failure.exists():
        s['execution']['history_dispatch_layout_failures']=1
    recovery=root/'batch-04/original-source-archive-recovery.json'
    if recovery.exists():
        s['execution'].setdefault('this_rollout_observed_recovery_failures', {}).update(
            dispatch_layout=1,review_source_archive_missing=1,diagnostic_path_preflight=1,fixture_namespace_preflight=1)
        s['execution']['latest_recovery_report']='reports/round13-production-integration-20261021/history-source-archive-recovery.json'
    # The old full status remains linked by the immutable index and historical
    # association reference; do not keep a redundant historical pointer here.
    s.pop('previous_projection_ref',None)
    payload=(json.dumps(s,ensure_ascii=False,indent=1,allow_nan=False)+'\n').encode('utf-8')
    assert len(payload)<10000
    report=dict(schema='native_history_fifty_cell_closure_summary',milestone_ref=m_ref,Root_review_ref=reference(review_path),
        previous_projection_ref=reference(batch/'status-before-adoption.json'),full_check_ref=full_ref,
        AER_closed=m['AER_closed'],AER_remaining=m['AER_remaining'],new_closed=m['new_closed'],
        Root_full_sample_count=len(samples),Root_full_review_all=False,
        descriptive_limited_closed_total=s['qualification']['descriptive_limited_closed'],
        scientifically_qualified_total=None,new_scientific_promotions=0,new_normal_samples=0,
        readback_median_seconds=m['readback_median_seconds'],incremental_check_seconds=m['original_incremental_check_seconds'],
        elapsed_to_Root_review_seconds=m['elapsed_to_Root_review_seconds'],status_bytes=len(payload),
        batch_timing_ref=timing_ref,elapsed_dispatch_through_projection_seconds=batch_wall,
        fresh_original_readbacks=len(dispatch['new_queue']),reused_successful_readbacks=len(dispatch['reused']),
        adoption_code_ref=reference(adoption_code),prior_dispatch_failure_ref=reference(failure) if failure.exists() else None,
        new_execution_failures=0,hard_rules=checks,new_AB=False,financial_stage_changes=False)
    local=WORKSPACE/f'reports/round13-production-integration-20261021/native-history-fifty-batch{number:02}.json'
    save(local,report)
    STATUS.write_bytes(payload)
    with (local.parent/'README.md').open('a',encoding='utf-8') as stream:
        stream.write(f"\n## 50格历史补证批{number:02}\n\nAER{m['AER_closed']}/1672，余{m['AER_remaining']}；新增闭合{m['new_closed']}、正常0、科学晋升0；Root完整抽核{len(samples)}格，其余逐格机器核验。回读中位{m['readback_median_seconds']:.3f}秒，新增格原检查{m['original_incremental_check_seconds']:.3f}秒；描述性限制闭合累计{s['qualification']['descriptive_limited_closed']}，执行失败0、研究脚本新增0；[全部原件与抽核](native-history-fifty-batch{number:02}.json)。\n")
    print(json.dumps(report,ensure_ascii=False),flush=True)


def main():
    parser = argparse.ArgumentParser(__doc__)
    parser.add_argument('command', choices=['classify','run','adopt'])
    parser.add_argument('--root', type=Path, required=True)
    parser.add_argument('--batch', type=int)
    parser.add_argument('--review',type=Path)
    args = parser.parse_args()
    assert str(args.root).casefold().startswith('\\\\fnos\\backtesting_archive\\')
    if args.command=='classify':
        classify(args.root)
    elif args.command=='run':
        assert args.batch and args.batch>0
        run_batch(args.root,args.batch)
    else:
        assert args.batch and args.review
        adopt(args.root,args.batch,args.review)


if __name__ == '__main__':
    main()
