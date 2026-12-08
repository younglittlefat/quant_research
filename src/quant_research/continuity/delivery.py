"""Evidence checks for one research round; execution and qualification stay lane-owned."""
from pathlib import Path
from stat import FILE_ATTRIBUTE_REPARSE_POINT, S_ISREG
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager, nullcontext
from contextvars import ContextVar
from copy import deepcopy
import math
import os
import re

import pandas as pd

from .contracts import require, verify_ref
from ..adapters.storage import RunStore, file_hash, read_json, write_json
from ..core.evaluation import paired_metrics
from ..core.experiment import canonical_hash, EvidenceError


COMPLETION_CONTRACT = {'version': 2, 'minimum_candidates': 5, 'economic_review': 'all_backtested',
                       'implementation_checks': True}
SUPPLEMENT_COMPLETION_CONTRACT = {**COMPLETION_CONTRACT, 'minimum_candidates': 0,
                                  'historical_supplement': True}
ANALYSIS_FIELDS = ('hypothesis', 'pnl_drivers', 'risk_and_regimes', 'cost_and_exposure',
                   'controls_and_qualification', 'decision')
RUST_TREND_AUDIT = 'qr-trend-native-independent-audit-v1'


def validate_implementation_inventory(spec, body, state, workspace='.'):
    if 'formed_service_study' in spec:
        from .formed_service_delivery import inventory
        inventory(spec, body, state, workspace)
        return
    if 'trend54_original42_ref' in spec:
        from .trend54_original42_contract import validate_inventory
        validate_inventory(spec, body, state, workspace)
        return
    if not body.get('completion_contract', {}).get('implementation_checks'):
        return
    mandate_hash = spec.get('mandate_sha256')
    version = next((v for v in state['versions'] if v.get('sha256') == mandate_hash), None) if mandate_hash else state['versions'][state['active_version']]
    require(version is not None, 'comparison frozen mandate is absent')
    mandate = version['mandate']
    if mandate['purpose'] != 'research':
        return
    from .period_coverage import implementation_constraints
    constraints = implementation_constraints(mandate, body, spec.get('candidate_id'), workspace)
    roles = spec.get('candidate_accounts', [r for r in spec['accounts'] if r.startswith(spec['candidate_role']+':')])
    for role in roles:
        check = spec['accounts'][role]['identity'].get('implementation_check')
        inactive = bool(check and check.get('historical_inactive_rule'))
        conditional = bool(check and check.get('conditional_observation'))
        if inactive:
            from .implementation import validate_inactive_inventory
            validate_inactive_inventory(check, spec, body, mandate, workspace)
        if conditional:
            from .implementation import validate_conditional_inventory
            validate_conditional_inventory(check, spec['accounts'][role]['identity'], spec, body, workspace)
        require(check and (check.get('status') == 'passed' or
                (inactive and check.get('status') == 'descriptive_not_activated') or
                (conditional and check.get('status') == 'descriptive_condition_not_activated')) and
                check.get('schema') in (1, 2, 3),
                'new candidate account inventory lacks actual implementation preflight', role=role)
        if check['schema'] == 3:
            require(body.get('scope') == 'historical_supplement',
                    'stateful source-input replay is restricted to frozen historical supplements')
        absence = check.get('historical_absence')
        if absence:
            require(body.get('scope') == 'historical_supplement' and spec.get('kind') == 'campaign',
                    'absent required participation is descriptive historical evidence only')
            plan = read_json(verify_ref(spec['plan_ref'], workspace))
            from .period_coverage import supplement_admission
            original = next(e for e in plan['experiments'] if e['item_id'] == spec['item_id'])
            admitted = supplement_admission([original], body, workspace, execution=False)
            require(plan.get('comparison_protocol') == 'descriptive_comparison_v1' and
                    absence.get('admission') == plan.get('historical_supplement') and
                    admitted['definitions'][spec['item_id']] == spec['candidate_id'] and
                    absence.get('original_requirement_passed') is False and
                    absence.get('required_instruments') and
                    set(absence['required_instruments']) <= set(check['declaration']['required_instruments']),
                    'historical absence differs from the exact archived-definition admission')
        identity = spec['accounts'][role]['identity']
        require(check['constraints_sha256'] == canonical_hash(constraints) and
                check['targets_sha256'] == identity['targets'] and check['receipt_sha256'] == identity['formation_receipt'],
                'implementation preflight differs from actual targets, receipt or mandate', role=role)


def candidate_identity(experiment):
    # Names, round numbers, cohorts and repaired runtime hashes cannot add candidates.
    return canonical_hash({k: re.sub(r'\s+', ' ', v.strip()) if isinstance(v, str) else v
        for k,v in experiment.items() if k in ('lane', 'formula', 'sources', 'timing',
            'universe', 'holding_sessions', 'decision_time', 'execution_time', 'timezone')})


def comparison_spec(state, trial_id, account_root, accounts, candidate_role):
    from .execution import variants
    trial = state['trials'][trial_id]
    mandate = state['versions'][trial['version']]['mandate']
    require(trial.get('experiment') and trial.get('candidate'), 'comparison requires a frozen economic trial')
    require(candidate_role in ('candidate', 'information'), 'unknown candidate role')
    providers = {candidate_role: trial['candidate'], **mandate['benchmarks']}
    for name, provider in trial.get('controls', {}).items():
        role = 'control:'+name if 'control:'+name+':normal' in accounts else name
        require(role not in providers, 'control overwrites candidate or Base')
        providers[role] = provider
    paths = variants(mandate['execution'])
    expected = {role+':'+variant for role in providers for variant in paths}
    require(set(accounts) == expected, 'comparison inventory lacks required roles or scenarios',
            missing=sorted(expected-set(accounts)), unexpected=sorted(set(accounts)-expected))
    for role, provider in providers.items():
        for variant, (cost, delay) in paths.items():
            row = accounts[role+':'+variant]; identity = row['identity']
            require(canonical_hash(identity) == row['account_id'], 'comparison account identity differs')
            require(identity['computation_files'].get('provider') == canonical_hash(provider),
                    'comparison account provider differs from frozen plan', role=role)
            require(identity['initial_cash'] == mandate['execution']['initial_cash'] and
                    identity['cost'] == cost and identity['delay'] == delay and not identity['withdrawal'],
                    'comparison capital or scenario differs from plan')
    return {'trial_id': trial_id, 'plan_hash': trial['plan_hash'],
            'mandate_sha256': state['versions'][trial['version']]['sha256'],
            'comparison_id': 'trial:'+trial_id+':'+canonical_hash({'root':str(Path(account_root).resolve())}),
            'candidate_id': candidate_identity(trial['experiment']),
            'provider_id': canonical_hash({'entrypoint':trial['candidate']['entrypoint']['sha256'],
                'function':trial['candidate']['function'], 'config':trial['candidate']['config'],
                'dependencies':sorted(r['sha256'] for r in trial['candidate']['dependencies'])}),
            'formula_key': trial['experiment']['formula_key'], 'name': trial['experiment']['mechanism'],
            'account_root': str(Path(account_root).resolve()), 'accounts': accounts,
            'candidate_role': candidate_role, 'base_role': mandate['target'],
            'pairs': {role+':'+variant: [candidate_role+':'+variant, role+':'+variant]
                      for role in providers if role != candidate_role for variant in paths},
            'window': trial['window'], 'initial_cash': mandate['execution']['initial_cash']}


# One account inspection operation owns these short-lived verified projections.
_progress_accounts = ContextVar('delivery_progress_accounts', default=None)


def _account_signature(path):
    try:
        manifest = read_json(path)
        folder = path.parent.resolve()
        def stamp(member, meta):
            return (str(member), meta.st_size, meta.st_mtime_ns, meta.st_ctime_ns, meta.st_dev, meta.st_ino)

        def member_stamp(info):
            name = info['file']
            member = folder / name
            if re.fullmatch(r'[A-Za-z0-9_-]+[.]parquet', name) and not Path(name).is_reserved():
                meta = member.lstat()
                if S_ISREG(meta.st_mode) and not getattr(meta, 'st_file_attributes', 0) & FILE_ATTRIBUTE_REPARSE_POINT:
                    return stamp(member, meta)
            member = member.resolve()
            require(member.is_relative_to(folder), 'account table path leaves root')
            return stamp(member, member.stat())

        members = manifest['tables'].values()
        operation = _progress_accounts.get()
        if operation is not None and folder.drive.startswith('\\\\') and len(members) > 1:
            tables = tuple(operation['pool'].map(member_stamp, members))
        else:
            tables = tuple(map(member_stamp, members))
        # Resolve the manifest separately after reading all members, so a
        # redirected parent between the two lookups still changes the signature.
        manifest_path = path.resolve()
        return (stamp(manifest_path, manifest_path.stat()), *tables)
    except (EvidenceError, KeyError, ValueError, OSError):
        return None  # First miss still takes the original full-verification/error path.


def _projection_key(row, manifest_sha, spec, start, version, period_digest):
    if period_digest is None:
        return None
    try:
        return (manifest_sha, canonical_hash(row['identity']), version, canonical_hash(start), period_digest,
                canonical_hash({k: spec.get(k) for k in ('window', 'sessions', 'required_tables')}))
    except (TypeError, ValueError):
        return None


def _account_readback_root(workspace, run_id=None):
    """Physical recovery only; frozen account roots and references stay intact."""
    from ..core.nas_paths import resolved_nas_unc
    workspace = Path(workspace)
    if resolved_nas_unc(workspace) is not None or os.environ.get('QR_STORAGE_BACKEND') == 'offline':
        # Existing offline engineering fixtures keep their own isolated root.
        root = workspace/'artifacts/research-sessions'
    else:
        from ..adapters.central import _evidence_read_store
        root = Path(_evidence_read_store().archive_root)/'quant_research/working/research-session-readbacks'
        require(resolved_nas_unc(root) is not None, 'account recovery requires NAS; no local fallback')
    return root/(run_id or '')/'readback'


def inspect_accounts(spec, *, frozen_refs=None, workspace=None, recovery_root=None, restore_missing_root=True,
                     summary_version=2, period_plan=None, rust_accounts=None):
    # Reuse a read connection only while inspecting immutable evidence. Every
    # original hash/schema/financial check below still runs; no data is cached.
    from ..adapters.central import read_evidence_operation
    with read_evidence_operation():
        return _inspect_accounts(spec, frozen_refs=frozen_refs, workspace=workspace,
            recovery_root=recovery_root, restore_missing_root=restore_missing_root,
            summary_version=summary_version, period_plan=period_plan, rust_accounts=rust_accounts)


def _inspect_accounts(spec, *, frozen_refs=None, workspace=None, recovery_root=None, restore_missing_root=True,
                      summary_version=2, period_plan=None, rust_accounts=None):
    """A saved candidate account enters the review denominator even after interruption."""
    if 'trend54_original42_ref' in spec:
        from .trend54_original42_contract import validate_spec
        validate_spec(spec, workspace or '.')
    declared_root = Path(spec['account_root']); actual_root = declared_root
    if not declared_root.exists() and frozen_refs and workspace is not None:
        mirror = Path(recovery_root or _account_readback_root(workspace))/canonical_hash({'root':str(declared_root)})
        # The original automatic-recovery gate stays in force. Reading a NAS
        # mirror already prepared by an explicit original-reader operation has
        # no copy capability; every original hash/NI/schema check still runs.
        if restore_missing_root or mirror.is_dir():
            actual_root = mirror
    store = RunStore(actual_root) if actual_root.exists() else None
    daily = {}; refs = []; missing = []; errors = []; summaries = {}; period_analysis = {}
    implementation_readback = {}
    from .account_summary import summarize_account, compare_summaries, trend_pnl
    period_digest = None
    operation = _progress_accounts.get()
    if operation is not None:
        if operation.get('single_root') and operation.get('root') != actual_root:
            operation['memo'].clear()
            operation['root'] = actual_root
        try: period_digest = canonical_hash(period_plan)
        except (TypeError, ValueError): pass
    starts = {}
    for candidate, reference in spec['pairs'].values():
        start = spec['accounts'][candidate]['identity'].get('implementation_check', {}).get('declaration', {}).get('signal_start')
        if start is not None:
            starts[candidate] = start; starts[reference] = start
    candidate_roles = spec.get('candidate_accounts', [role for role in spec['accounts'] if role.startswith(spec['candidate_role']+':')])
    observed_candidate = any(role in (frozen_refs or {}) for role in candidate_roles)
    for role,row in spec['accounts'].items():
        manifest_path = actual_root/'accounts'/row['account_id']/'manifest.json'
        declared_manifest = declared_root/'accounts'/row['account_id']/'manifest.json'
        if actual_root != declared_root and role in frozen_refs and restore_missing_root:
            try:
                manifest_ref = {'path': str(declared_manifest), 'sha256': frozen_refs[role]['manifest_sha256']}
                manifest = read_json(verify_ref(manifest_ref, workspace))
                manifest_path.parent.mkdir(parents=True, exist_ok=True)
                for table in manifest['tables'].values():
                    destination = (manifest_path.parent/table['file']).resolve()
                    require(destination.is_relative_to(manifest_path.parent.resolve()), 'restored table leaves account')
                    reference = {'path': str(declared_manifest.parent/table['file']), 'sha256': table['sha256']}
                    if not destination.exists(): destination.write_bytes(verify_ref(reference, workspace).read_bytes())
                    require(file_hash(destination) == table['sha256'], 'restored account table differs')
                if not manifest_path.exists(): manifest_path.write_bytes(verify_ref(manifest_ref, workspace).read_bytes())
                require(file_hash(manifest_path) == manifest_ref['sha256'], 'restored account manifest differs')
            except (EvidenceError, KeyError, ValueError, OSError) as exc:
                errors.append({'role':role, 'reason':str(exc)}); continue
        if not manifest_path.exists():
            missing.append(role); continue
        if role in candidate_roles:
            observed_candidate = True
        try:
            store = store or RunStore(actual_root)
            manifest_sha = file_hash(manifest_path)
            aid = row['account_id']
            rust_ref = (rust_accounts or {}).get(role)
            if rust_ref is not None:
                require(rust_ref['account_id'] == aid and rust_ref['manifest_sha256'] == manifest_sha,
                        'Rust account manifest binding differs', role=role)
            if frozen_refs and role in frozen_refs:
                require(frozen_refs[role]['account_id'] == aid and manifest_sha == frozen_refs[role]['manifest_sha256'],
                        'account changed since fixed native audit', role=role)
            key = signature = None
            if operation is not None:
                if summary_version == 2:
                    operation['remaining'][aid] -= 1
                key = _projection_key(row, manifest_sha, spec, starts.get(role), summary_version, period_digest)
                if key is not None and rust_ref is not None:
                    key = (*key, canonical_hash(rust_ref['audit']))
                cached = operation['memo'].get(aid, {}).get(key)
                if key is not None:
                    signature = _account_signature(manifest_path)
                if cached is not None:
                    previous = cached['signatures'].get(manifest_path)
                    if previous is None:
                        # A new physical copy must independently prove all bytes and schemas.
                        # The manifest digest binds the first complete financial audit to this copy.
                        store.verify_account_files(aid, row['identity'])
                        require(file_hash(manifest_path) == manifest_sha and signature is not None
                                and _account_signature(manifest_path) == signature,
                                'account changed while rechecking original bytes', role=role)
                        cached['signatures'][manifest_path] = signature
                    else:
                        require(signature == previous,
                                'account changed during operation after full verification', role=role)
                    daily[role] = cached['daily'].copy()
                    summaries[role] = deepcopy(cached['summary'])
                    if period_plan is not None:
                        period_analysis[role] = deepcopy(cached['period'])
                    if cached.get('implementation_readback') is not None:
                        implementation_readback[role] = deepcopy(cached['implementation_readback'])
                    refs.append({'path': str(declared_manifest), 'sha256': manifest_sha})
                    refs.extend({'path': str(declared_manifest.parent/name), 'sha256': digest}
                                for name, digest in cached['tables'])
                    if operation['remaining'][aid] <= 0:
                        operation['memo'].pop(aid, None)
                    continue
            errors_start = len(errors)
            tables, manifest = store.load_account(row['account_id'], row['identity'], required=True)
            require(manifest['audit'].get('status') == 'passed', 'account audit failed', role=role)
            if rust_ref is not None:
                require(rust_ref['audit'] == manifest['audit'], 'Rust account audit binding differs', role=role)
            require(set(spec.get('required_tables', [])) <= set(tables), 'native account tables are incomplete', role=role)
            frame = tables['daily_equity'].copy()
            frame['trade_date'] = pd.to_datetime(frame.trade_date)
            require(frame.trade_date.is_unique and frame.trade_date.is_monotonic_increasing,
                    'account calendar is not unique and ordered', role=role)
            values = frame.set_index('trade_date').daily_return
            require(len(values) >= 2 and values.notna().all() and
                    all(math.isfinite(float(v)) and float(v) > -1 for v in values),
                    'account return series is invalid', role=role)
            require(values.index[0].date() >= pd.Timestamp(spec['window']['start']).date() and
                    values.index[-1].date() <= pd.Timestamp(spec['window']['end']).date(),
                    'account leaves frozen cohort', role=role)
            if spec.get('sessions'):
                require(values.index.equals(pd.DatetimeIndex(spec['sessions'])), 'account has an incomplete frozen calendar', role=role)
            # Both consumers use the same just-verified tables. Keep this projection
            # inside the current book and preserve its native NAV reconciliation.
            native_pnl = None
            if period_plan is not None and summary_version >= 2 and {
                    'daily_account', 'positions', 'fills', 'corporate_actions', 'execution_contract'} <= tables.keys():
                native_pnl = trend_pnl(tables)
            summaries[role] = summarize_account(tables, row['identity'], signal_start=starts.get(role),
                                                version=summary_version, native_pnl=native_pnl)
            if period_plan is not None:
                from .period_coverage import analyze
                period_analysis[role] = analyze(tables, row['identity'], period_plan, native_pnl=native_pnl)
            daily[role] = values
            require(file_hash(manifest_path) == manifest_sha,
                    'account manifest changed while verifying original bytes', role=role)
            refs.append({'path': str(declared_manifest), 'sha256': manifest_sha})
            refs.extend({'path':str(declared_manifest.parent/info['file']), 'sha256':info['sha256']}
                        for info in manifest['tables'].values())
            if 'formed_service_study' in spec and role in candidate_roles:
                from .formed_service_delivery import implementation_readback as formed_readback
                from ..adapters.central import CentralStore
                target_sha=row['identity']['targets']
                if operation is None:
                    target_grid=read_json(CentralStore().resolve(target_sha))
                else:
                    if operation.get('formed_targets_sha')!=target_sha:
                        operation['formed_targets']=read_json(CentralStore().resolve(target_sha))
                        operation['formed_targets_sha']=target_sha
                    target_grid=operation['formed_targets']
                implementation_readback[role]=formed_readback(tables,row['identity'],spec['sessions'],
                                                              target_grid[row['identity']['role']])
            if row['identity'].get('implementation_check'):
                from .implementation import inspect_participation
                prepared = row['identity']['implementation_check']
                if prepared.get('schema') == 3:
                    native = manifest['audit'].get('stateful_policy', {})
                    require(native.get('status') == 'passed' and native.get('initial_policy_state') == 'empty'
                            and native.get('policy_source_sha256') == prepared['declaration']['policy_source_sha256'],
                            'stateful account lacks exact native request/fill audit', role=role)
                check = inspect_participation(tables, row['identity']['implementation_check'], row['identity']['delay'])
                from .implementation import inactive_observation_matches, conditional_observation_matches
                status_ok = (check['status'] == 'passed' or inactive_observation_matches(prepared, check) or
                             conditional_observation_matches(prepared, check))
                audit = manifest['audit']
                if (rust_ref is not None and audit.get('schema') == RUST_TREND_AUDIT and
                        'implementation' not in audit and prepared.get('schema') == 2 and status_ok):
                    require({'targets', 'fills', 'positions'} <= tables.keys() and
                            prepared['targets_sha256'] == row['identity']['targets'] and
                            prepared['receipt_sha256'] == row['identity']['formation_receipt'],
                            'Rust implementation readback differs from frozen formation', role=role)
                    implementation_readback[role] = {'account_id': aid, 'manifest_sha256': manifest_sha,
                                                     'implementation': check}
                elif audit.get('implementation') != check or not status_ok:
                    errors.append({'role':role, 'reason':'actual new-rule implementation failed or receipt differs',
                                   'implementation':check})
            if operation is not None and key is not None and signature is not None:
                require(_account_signature(manifest_path) == signature,
                        'account changed while rechecking original bytes', role=role)
                # Failed implementation/audit projections are never promoted or reused.
                if len(errors) == errors_start and operation['remaining'][aid] > 0:
                    operation['memo'].setdefault(aid, {})[key] = {
                        'signatures': {manifest_path: signature}, 'daily': daily[role].copy(),
                        'summary': deepcopy(summaries[role]), 'period': deepcopy(period_analysis.get(role)),
                        'implementation_readback': deepcopy(implementation_readback.get(role)),
                        'tables': [(info['file'], info['sha256']) for info in manifest['tables'].values()]}
                elif operation['remaining'][aid] <= 0:
                    operation['memo'].pop(aid, None)
        except (EvidenceError, KeyError, ValueError, OSError) as exc:
            errors.append({'role': role, 'reason': str(exc)})
    comparisons = {}; cohorts = {}
    conditions = {role:row['identity'] for role,row in spec['accounts'].items()}
    if spec.get('recovery_of'):
        from .campaign_recovery import comparison_identities
        conditions = comparison_identities(spec, workspace or Path.cwd())
    mixed_execution = any(conditions.get(candidate, {}).get('execution_sources') !=
                          conditions.get(base, {}).get('execution_sources')
                          for candidate, base in spec['pairs'].values())
    source_contract = None
    source_contract_invalid = False
    if mixed_execution:
        try:
            from .trend_single_etf_contract import execution_sources as planned_execution_sources
            source_contract = planned_execution_sources(spec, conditions, workspace)
        except (EvidenceError, KeyError, TypeError, ValueError, OSError):
            source_contract_invalid = True
    for key,(candidate,base) in spec['pairs'].items():
        if candidate not in daily or base not in daily:
            continue
        a,b = daily[candidate],daily[base]
        ia,ib = conditions[candidate],conditions[base]
        if 'trend54_original42_ref' in spec:
            from .trend54_original42_contract import pair_inputs
            a, b = pair_inputs(spec, key, a, b, workspace or '.')
        else:
            if 'execution_sources' in ia or 'execution_sources' in ib:
                candidate_sources = ia.get('execution_sources')
                base_sources = ib.get('execution_sources')
                same_sources = (
                    isinstance(candidate_sources, dict) and bool(candidate_sources)
                    and isinstance(base_sources, dict) and bool(base_sources)
                    and candidate_sources == base_sources
                    and isinstance(ia.get('sources'), dict) and isinstance(ib.get('sources'), dict)
                    and all(ia['sources'].get(k) == v for k, v in candidate_sources.items())
                    and all(ib['sources'].get(k) == v for k, v in base_sources.items()))
                sources_match = (not source_contract_invalid and
                    (candidate_sources == source_contract.get(candidate) and
                     base_sources == source_contract.get(base)
                     if source_contract is not None else same_sources))
            else:
                sources_match = ia.get('sources') == ib.get('sources')
            if not a.index.equals(b.index) or not sources_match or any(ia.get(k) != ib.get(k)
                    for k in ('engine','initial_cash','cost','delay','withdrawal','execution_session',
                              'execution_units','slot_limit','account_window')):
                errors.append({'role': key, 'reason': 'candidate and comparison conditions differ'}); continue
        comparisons[key] = paired_metrics(a,b)
        cohorts[key] = {'start': str(a.index[0].date()), 'end': str(a.index[-1].date()),
                        'sessions': len(a), 'initial_cash': spec['initial_cash']}
    complete = not missing and not errors and set(comparisons) == set(spec['pairs'])
    return {**({'period_analysis':period_analysis} if period_plan is not None else {}),
            **({'implementation_readback': implementation_readback} if implementation_readback else {}),
            'backtested': observed_candidate, 'complete': complete, 'missing_roles': missing,
            'errors': errors, 'comparisons': comparisons, 'cohorts': cohorts, 'account_refs': refs,
            'implementation_status': {role: {'status': row['identity']['implementation_check']['status'],
                'original_rule_implementation_passed': False, 'actual_rule_formations': 0}
                for role, row in spec['accounts'].items()
                if row['identity'].get('implementation_check', {}).get('historical_inactive_rule')},
            **({'conditional_observation_status': {role:{'status':row['identity']['implementation_check']['status'],
                'original_required_participation_passed':False, 'scientific_qualification':False,
                'authorization_ref':row['identity']['implementation_check']['conditional_observation']['authorization_ref']}
                for role,row in spec['accounts'].items()
                if row['identity'].get('implementation_check', {}).get('conditional_observation')}}
               if any(row['identity'].get('implementation_check', {}).get('conditional_observation')
                      for row in spec['accounts'].values()) else {}),
            'account_summary': {'version':summary_version, 'roles':summaries, 'differences':{key:compare_summaries(summaries[a],summaries[b])
                for key,(a,b) in spec['pairs'].items() if a in summaries and b in summaries}}}


def build_review(spec, *, report_ref, analysis, evidence_refs, output, workspace, observed=None):
    """Bind researcher-written analysis to recomputed account metrics, without rerunning trading."""
    require(set(analysis) == set(ANALYSIS_FIELDS) and all(isinstance(v,str) and v.strip()
            for v in analysis.values()), 'economic review needs six substantive analysis sections')
    require(evidence_refs, 'economic analysis requires detailed evidence references')
    report = verify_ref(report_ref, workspace)
    require(Path(report_ref['path']).suffix.lower() == '.md' and report.read_text(encoding='utf-8').strip(),
            'economic review needs a readable report')
    for ref in evidence_refs: verify_ref(ref, workspace)
    observed = inspect_accounts(spec) if observed is None else observed
    require(observed['backtested'], 'no candidate accounts to review')
    value = {'summary_version':2, 'trial_id': spec.get('trial_id'), 'comparison_id': spec.get('comparison_id'), 'candidate_id': spec['candidate_id'],
             'comparison_sha256': canonical_hash(spec), 'report_ref': report_ref,
             'analysis': analysis, 'evidence_refs': evidence_refs, **observed}
    write_json(output, value)
    return {'path': str(Path(output).resolve()), 'sha256': file_hash(output)}


def _review_source_refs(refs, workspace):
    """A historical review names a sealed source version, not the current checkout.

    Only source evidence may resolve a changed local path to an already registered
    exact NAS object. Account books, reports and executable providers stay strict.
    Frozen review bytes and their original provenance paths are never rewritten.
    """
    import os
    from ..adapters.central import CentralStore
    result = []
    for ref in refs:
        local = Path(workspace)/ref['path']
        if local.suffix == '.py' and local.is_file() and file_hash(local) != ref['sha256']:
            require(os.environ.get('QR_STORAGE_BACKEND') != 'offline', 'offline historical source is changed')
            archived = CentralStore().resolve(ref['sha256'])
            require(file_hash(archived) == ref['sha256'], 'historical source archive differs')
            result.append({'path':str(archived), 'sha256':ref['sha256']})
        else:
            result.append(ref)
    return result


def verify_review(ref, spec, observed, workspace):
    review = read_json(verify_ref(ref, workspace))
    require(review.get('comparison_sha256') == canonical_hash(spec) and
            review.get('candidate_id') == spec['candidate_id'], 'economic review belongs to another comparison')
    require(set(review.get('analysis', {})) == set(ANALYSIS_FIELDS) and
            all(isinstance(v,str) and v.strip() for v in review['analysis'].values()),
            'economic review analysis is incomplete')
    report = verify_ref(review['report_ref'], workspace)
    require(Path(review['report_ref']['path']).suffix.lower() == '.md' and report.read_text(encoding='utf-8').strip(), 'missing readable economic review')
    require(review.get('evidence_refs'), 'economic review lacks detailed evidence')
    sources = _review_source_refs(review['evidence_refs'], workspace)
    for r in sources: verify_ref(r, workspace)
    for field in ('backtested','complete','missing_roles','errors','comparisons','cohorts','account_refs'):
        require(review.get(field) == observed[field], 'economic review differs from actual accounts', field=field)
    require(review.get('implementation_readback') == observed.get('implementation_readback'),
            'economic review implementation readback differs from actual accounts')
    if 'period_analysis' in observed:
        require(review.get('period_analysis') == observed['period_analysis'],
                'economic review lacks or differs from actual period analysis')
    version = review.get('summary_version')
    if version is not None:
        require(version in (1, 2), 'unknown economic summary version')
        expected = observed
        if version != observed['account_summary']['version']:
            refs = {r['path']:r['sha256'] for r in observed['account_refs']}
            frozen = {}
            for role, row in spec['accounts'].items():
                path = str(Path(spec['account_root'])/'accounts'/row['account_id']/'manifest.json')
                if path in refs: frozen[role] = {'account_id':row['account_id'],'manifest_sha256':refs[path]}
            expected = inspect_accounts(spec, frozen_refs=frozen, workspace=workspace, summary_version=version)
        require(review.get('account_summary') == expected['account_summary'],
                'economic review summary differs from actual accounts')
    return [ref, review['report_ref'], *sources, *observed['account_refs']]


def inspect_comparison(spec, body, state, workspace, *, loaded_period_plan=None):
    """Use sealed evaluation identities when accounts need a new local projection."""
    final_refs = None; eligible = False; evidence = []; proof_error = None; rust_accounts = None
    try:
        validate_implementation_inventory(spec, body, state, workspace)
        if spec.get('kind') == 'campaign':
            from .campaign_delivery import final_result
            deliveries = [row for row in body['deliveries'] if row.get('comparison_id') == spec['comparison_id'] and row['status'] == 'completed']
            if deliveries:
                result_ref = deliveries[0]['result_ref']; result = read_json(verify_ref(result_ref, workspace))
                final_refs = final_result(spec, workspace, result=result, result_ref=result_ref, session=body)
                eligible = True
                evidence = [spec['plan_ref'], spec['workload_ref'], result_ref]
            version = next((v for v in state['versions'] if v.get('sha256') == spec.get('mandate_sha256')), None)
            mandate = version['mandate'] if version is not None else {}
            if (body.get('lane') == 'trend_following' and
                    mandate.get('efficiency_policy', {}).get('execution_mode') == 'signed_service_batch_v1'):
                path = Path(spec['result_path'])
                collected = result if deliveries else (read_json(path) if path.is_file() else {})
                if any(ref.get('audit', {}).get('schema') == RUST_TREND_AUDIT and
                       'implementation' not in ref['audit'] for ref in collected.get('accounts', {}).values()):
                    from .provider_binding import _signed_service_result
                    if 'formed_service_study' in spec:
                        from .formed_service_delivery import verified_accounts
                        rust_accounts = final_refs or verified_accounts(spec, workspace)
                    else:
                        rust_accounts = _signed_service_result(body, mandate, workspace, spec, collected, receipt_only=True)
                    final_refs = rust_accounts
        else:
            trial = state['trials'][spec['trial_id']]; finding = trial.get('outcome', {}).get('finding', {})
            evaluation_path = Path(trial.get('evaluation_ref', {}).get('path', '.'))
            if not evaluation_path.is_absolute():
                evaluation_path = Path(body.get('origin_workspace', workspace))/evaluation_path
            if (trial.get('evaluation_ref') and
                    evaluation_path.parent.resolve() == Path(spec['account_root']).resolve()):
                evaluation = read_json(verify_ref(trial['evaluation_ref'], workspace))
                require(evaluation['plan_hash'] == trial['plan_hash'], 'fixed account evaluation changed')
                bundle_ref = {'path':str(Path(spec['account_root'])/'accounts.json'), 'sha256':evaluation['accounts_sha256']}
                final_refs = read_json(verify_ref(bundle_ref, workspace))['accounts']
                eligible = trial['status'] == 'completed'; evidence = [trial['evaluation_ref'], bundle_ref]
            elif (finding.get('account_refs') and
                    Path(finding.get('account_root', spec['account_root'])).resolve() == Path(spec['account_root']).resolve()):
                require(finding.get('comparison_protocol') == 'descriptive_comparison_v1' and
                        finding.get('plan_hash') == trial['plan_hash'], 'descriptive evaluation identity differs')
                final_refs = finding['account_refs']
                eligible = trial['status'] == 'completed' and finding.get('descriptive_comparison_complete') is True
            if finding.get('required_sleeve_participation'):
                from .implementation import conditional_observation_matches
                eligible = eligible and all(row['passed'] or conditional_observation_matches(
                    spec['accounts'][role]['identity'].get('implementation_check', {}), row)
                    for role,row in finding['required_sleeve_participation'].items())
        if final_refs is not None:
            require(set(final_refs) == set(spec['accounts']), 'evaluated account inventory differs')
    except (EvidenceError, KeyError, ValueError, OSError) as exc:
        proof_error = str(exc); eligible = False
    # Preserve earlier partial reviews even after a successful completion.
    # Without a final bundle they recover only the books actually observed.
    reviewed_refs = {}
    saved_reviews = [row for row in body['deliveries'] if row.get('comparison_id') == spec.get('comparison_id')
                     and row.get('economic_review_ref')]
    for row in saved_reviews:
        review = read_json(verify_ref(row['economic_review_ref'], workspace))
        require(review['comparison_sha256'] == canonical_hash(spec), 'attempt review identity changed')
        evidence.extend([row['economic_review_ref'], review['report_ref'],
                         *_review_source_refs(review['evidence_refs'], workspace), *review['account_refs']])
        # A single review cannot conflict with another attempt, and a sealed
        # inventory already tells inspect_accounts which manifests to check.
        if final_refs is not None and len(saved_reviews) == 1:
            continue
        # Each saved role may repeat all nine physical files of its actual Base.
        # Resolve aliases as before, once per distinct spelling in this review.
        from ..adapters.storage import _parallel
        refs = review['account_refs']
        names = list(dict.fromkeys(r['path'] for r in refs))
        if len(names) >= 32:
            resolved = dict(zip(names, _parallel(lambda name: str(Path(name).resolve()), names)))
            hashes = {resolved[r['path']]: r['sha256'] for r in refs}
        else:
            hashes = {str(Path(r['path']).resolve()): r['sha256'] for r in refs}
        attempt_refs = {role:{'account_id':account['account_id'], 'manifest_sha256':hashes[path]}
            for role,account in spec['accounts'].items()
            if (path := str((Path(spec['account_root'])/'accounts'/account['account_id']/'manifest.json').resolve())) in hashes}
        for role, ref in attempt_refs.items():
            require(role not in reviewed_refs or reviewed_refs[role] == ref, 'partial account changed across frozen reviews')
            reviewed_refs[role] = ref
    if final_refs is None:
        final_refs = reviewed_refs or None
    period_plan = None
    if body.get('period_coverage_policy') and body.get('period_plan_ref'):
        from .period_coverage import load_plan
        period_plan, plan_refs = loaded_period_plan if loaded_period_plan is not None else load_plan(
            body['period_plan_ref'], workspace, lane=body['lane'], started_at=body['started_at'])
        evidence.extend(plan_refs)
    recovery_root = (_account_readback_root(workspace, body['run_id'])
                     if not Path(spec['account_root']).exists() else None)
    observed = inspect_accounts(spec, frozen_refs=final_refs, workspace=workspace, period_plan=period_plan,
        recovery_root=recovery_root, rust_accounts=rust_accounts,
        restore_missing_root=not Path(body.get('origin_workspace',body.get('runtime_location',{}).get('workspace',workspace))).exists())
    if proof_error: observed['errors'].append({'reason':proof_error}); observed['complete'] = False
    return observed, eligible and observed['complete'], evidence


@contextmanager
def account_projections(specs, *, single_root=False):
    """Reuse successful scoped projections without retaining decoded books."""
    try:
        remaining = Counter(r['account_id'] for spec in specs for r in spec['accounts'].values())
    except (KeyError, TypeError, ValueError, OSError):
        remaining = Counter()
    pool = ThreadPoolExecutor(max_workers=4, thread_name_prefix='account-evidence-stat')
    operation = {'memo': {}, 'remaining': remaining, 'single_root': single_root, 'pool': pool}
    token = _progress_accounts.set(operation)
    try:
        yield
    finally:
        operation['memo'].clear()
        operation['remaining'].clear()
        pool.shutdown(wait=True)
        _progress_accounts.reset(token)


def progress(body, state, workspace, *, store=None):
    from .session import readonly_session_reads
    reads = (readonly_session_reads() if store is not None and body.get('lane') == 'trend_following'
             and body.get('scope') == 'research' else nullcontext())
    with reads, account_projections(body.get('comparisons', [])):
        return _progress(body, state, workspace, store=store)


def _progress(body, state, workspace, *, store=None):
    rows = []; evidence = []; backtested = set(); completed = set(); reviewed = set()
    formula_owners = {}; provider_owners = {}; incomplete_campaigns = []
    zero_successors = {}
    for repair in body.get('provider_execution_repairs', []):
        if repair.get('schema') != 'native_provider_execution_repair_v2':
            continue
        from .campaign_zero_account_repair import validate_zero_account_successor
        for successor, ref in repair['zero_account_repair_refs'].items():
            row = read_json(verify_ref(ref, workspace))
            selected = [spec for spec in body.get('comparisons', []) if spec['comparison_id'] == successor]
            require(len(selected) <= 1, 'zero-account successor comparison is duplicated')
            old_id, new_id, proof_ref = validate_zero_account_successor(
                row, body, workspace, new_spec=selected[0] if selected else None)
            require(new_id == successor and row['old_binding_ref'] == repair['previous_binding_ref'] and
                    row['new_binding_ref'] == repair['next_binding_ref'] and old_id not in zero_successors,
                    'zero-account repair has conflicting provider history or successors')
            zero_successors[old_id] = new_id
            evidence.extend([ref, proof_ref])
    for old_id in zero_successors:
        seen = {old_id}; cursor = zero_successors[old_id]
        while cursor in zero_successors:
            require(cursor not in seen, 'zero-account successor cycle is forbidden')
            seen.add(cursor); cursor = zero_successors[cursor]
    loaded_period_plan = None
    if body.get('period_coverage_policy') and body.get('period_plan_ref'):
        from .period_coverage import load_plan
        loaded_period_plan = load_plan(body['period_plan_ref'], workspace,
                                      lane=body['lane'], started_at=body['started_at'])
    scope_ids = None
    if body.get('period_scope_ref'):
        from .period_coverage import load_scope
        scope_ids, _ = load_scope(body, loaded_period_plan[0], workspace)
    for spec in body.get('comparisons', []):
        try:
            if spec.get('kind') == 'campaign':
                from .campaign_delivery import comparison_spec as campaign_spec
                current = campaign_spec(state, spec['plan_ref'], spec['workload_ref'], spec['account_root'], workspace)
                selector = ('comparison_id', spec['comparison_id'])
            else:
                trial = state['trials'].get(spec.get('trial_id'))
                require(trial and trial['plan_hash'] == spec['plan_hash'], 'registered comparison plan changed')
                current = comparison_spec(state, spec['trial_id'], spec['account_root'], spec['accounts'], spec['candidate_role'])
                selector = ('comparison_id', spec['comparison_id'])
            require(current == spec, 'registered comparison differs from frozen trial')
            cid = spec['candidate_id']
            # Exact formula keys also deduplicate variations in descriptive whitespace or names.
            formula_owner = formula_owners.get(spec['formula_key'])
            provider_owner = provider_owners.get(spec['provider_id'])
            require(not formula_owner or not provider_owner or formula_owner == provider_owner,
                    'candidate identities conflict; reconcile formula and provider ownership')
            cid = formula_owner or provider_owner or cid
            formula_owners[spec['formula_key']] = provider_owners[spec['provider_id']] = cid
            observed, valid, proof_refs = inspect_comparison(spec, body, state, workspace,
                                                           loaded_period_plan=loaded_period_plan)
            evidence.extend(proof_refs)
            review_refs = [d['economic_review_ref'] for d in body['deliveries']
                           if d.get(selector[0]) == selector[1] and d.get('economic_review_ref')]
            is_reviewed = False; review_errors = []
            for ref in review_refs:
                try:
                    evidence.extend(verify_review(ref,spec,observed,workspace)); is_reviewed = True
                except (EvidenceError,KeyError,ValueError,OSError) as exc:
                    review_errors.append(str(exc))
            if observed['backtested']: backtested.add(cid)
            requirement_id = spec.get('recovery_of') or spec.get('trial_id') or spec['comparison_id']
            if spec['comparison_id'] in zero_successors:
                require(not observed['backtested'], 'zero-account predecessor acquired actual accounts')
                while requirement_id in zero_successors:
                    requirement_id = zero_successors[requirement_id]
            if spec.get('trial_id'):
                current_trial = state['trials'][spec['trial_id']]
                while current_trial.get('repair_of'):
                    parent = state['trials'][current_trial['repair_of']]
                    current_mandate = state['versions'][current_trial['version']]['mandate']
                    parent_mandate = state['versions'][parent['version']]['mandate']
                    if (candidate_identity(current_trial['experiment']) != candidate_identity(parent['experiment']) or
                            current_trial['window'] != parent['window'] or current_trial.get('controls') != parent.get('controls') or
                            any(current_mandate[k] != parent_mandate[k] for k in ('benchmarks','execution','constraints'))):
                        break
                    requirement_id = parent['trial_id']; current_trial = parent
            rows.append({'trial_id': spec.get('trial_id'), 'comparison_id': spec.get('comparison_id'),
                         'requirement_id': requirement_id,
                         'campaign_id': spec.get('campaign_id'), 'item_id': spec.get('item_id'),
                         'candidate_id': cid, 'name': spec['name'],
                         'backtested': observed['backtested'], 'comparable': valid,
                         'economic_review': is_reviewed, 'missing_roles': observed['missing_roles'],
                         **({'period_accounts':{role:{'opening_cash_start':a['opening_cash_start'],
                                'calendar_sha256':a['periods']['continuous']['calendar_sha256']}
                             for role,a in observed['period_analysis'].items()}}
                            if 'period_analysis' in observed else {}),
                         'errors': observed['errors']+review_errors, 'cohorts': observed['cohorts'],
                         'comparisons': observed['comparisons']})
        except (EvidenceError, KeyError, ValueError, OSError) as exc:
            if scope_ids is None or spec.get('candidate_id') in scope_ids:
                raise
            # Failed historical inspection remains visible; a later goal does
            # not certify it or silently drop its original account inventory.
            known_result = any(d.get('comparison_id') == spec['comparison_id'] and d.get('result_ref')
                               for d in body['deliveries'])
            if known_result:
                backtested.add(spec['candidate_id'])
            rows.append({'trial_id':spec.get('trial_id'), 'comparison_id':spec['comparison_id'],
                         'requirement_id':spec.get('trial_id') or spec['comparison_id'],
                         'campaign_id':spec.get('campaign_id'), 'item_id':spec.get('item_id'),
                         'candidate_id':spec['candidate_id'], 'name':spec['name'],
                         'backtested':bool(known_result), 'comparable':False, 'economic_review':False,
                         'missing_roles':list(spec['accounts']), 'cohorts':{}, 'comparisons':{},
                         'errors':[{'reason':str(exc), 'status':'deferred_scope_history_inspection_failed'}]})
    # All backtested attempts of a repeated candidate must be explained, not only its best attempt.
    # A successful fenced retry repairs its original comparison. Separate
    # cohorts still each need a complete result; every attempt needs a review.
    completed = {cid for cid in backtested if all(
        any(r['comparable'] for r in rows if r['candidate_id'] == cid and r['requirement_id'] == requirement)
        for requirement in {r['requirement_id'] for r in rows if r['candidate_id'] == cid})}
    reviewed = {cid for cid in backtested if all(r['economic_review'] for r in rows
                if r['candidate_id'] == cid and r['backtested'])}
    known_trials = {r['trial_id'] for r in rows if r.get('trial_id')}
    for key,t in state['trials'].items():
        if t.get('planned_at','') >= body['started_at'] and t.get('experiment') and key not in known_trials:
            if t.get('evaluation_ref') or t.get('outcome',{}).get('finding',{}).get('development_accounts',0):
                incomplete_campaigns.append({'trial_id':key,'reason':'economic result has no registered comparison',
                    **({'candidate_id':candidate_identity(t['experiment'])} if scope_ids is not None else {})})
    repair_successors = {}
    for repair in body.get('campaign_repairs', []):
        from .campaign_delivery import validate_repair
        old_id, new_id, refs = validate_repair(repair, body, state, workspace)
        require(old_id not in repair_successors, 'campaign repair has multiple successors')
        repair_successors[old_id] = new_id
        evidence.extend(refs)
    item_successors = {}
    for replacement in body.get('campaign_item_replacements', []):
        from .campaign_delivery import validate_item_replacement
        old_id, new_id, item_ids, refs = validate_item_replacement(replacement, body, state, workspace)
        require(old_id not in repair_successors, 'campaign has both whole and item replacements')
        for item_id in item_ids:
            require((old_id, item_id) not in item_successors, 'campaign item has multiple replacements')
            item_successors[old_id, item_id] = new_id
        evidence.extend(refs)
    for registered in body.get('campaigns', []):
        plan = read_json(verify_ref(registered['plan_ref'], workspace))
        # Legacy trial links remain readable; new native items use their own
        # frozen campaign/workload identity, without creating duplicate trials.
        linked = registered.get('trial_ids', {})
        plan_id = canonical_hash(plan)
        for item in plan['experiments']:
            native = any(row.get('campaign_id') == plan_id and row.get('item_id') == item['item_id'] for row in rows)
            successor = item_successors.get((plan_id, item['item_id']), repair_successors.get(plan_id))
            repaired = any(row.get('campaign_id') == successor and
                           row.get('item_id') == item['item_id'] and row['comparable'] for row in rows)
            if not native and not repaired and linked.get(item['item_id']) not in known_trials:
                incomplete_campaigns.append({'campaign_item':item['item_id'],
                    'reason':'campaign item lacks a frozen native workload and actual Base comparison',
                    **({'candidate_id':candidate_identity(item)} if scope_ids is not None else {})})
    contract = body.get('completion_contract') or COMPLETION_CONTRACT
    ready = (len(completed) >= contract['minimum_candidates'] and bool(backtested) and
             reviewed == backtested and not incomplete_campaigns)
    full_task_history = None
    if scope_ids is not None:
        full_task_history = {'N':len(completed), 'M':len(backtested), 'R':len(reviewed),
                             'research_ready':ready and not any(
                                 isinstance(e,dict) and e.get('status') == 'deferred_scope_history_inspection_failed'
                                 for r in rows for e in r['errors']),
                             'unbound_results':incomplete_campaigns,
                             'candidate_errors':[{'comparison_id':r['comparison_id'], 'errors':r['errors']}
                                                 for r in rows if r['errors']]}
        selected = set(scope_ids)
        original_ids = {s['comparison_id']:s['candidate_id'] for s in body.get('comparisons', [])}
        current_rows = [{**r, 'candidate_id':original_ids[r['comparison_id']]} for r in rows
                        if original_ids[r['comparison_id']] in selected]
        backtested = {r['candidate_id'] for r in current_rows if r['backtested']}
        completed = {cid for cid in backtested if all(
            any(r['comparable'] for r in current_rows if r['candidate_id'] == cid and r['requirement_id'] == requirement)
            for requirement in {r['requirement_id'] for r in current_rows if r['candidate_id'] == cid})}
        reviewed = {cid for cid in backtested if all(r['economic_review'] for r in current_rows
                                                    if r['candidate_id'] == cid and r['backtested'])}
        incomplete_campaigns = [r for r in incomplete_campaigns if r['candidate_id'] in selected]
        ready = (len(completed) >= contract['minimum_candidates'] and bool(backtested) and
                 reviewed == backtested and not incomplete_campaigns)
    from .reference_delivery import progress as reference_progress
    matrix, matrix_refs = reference_progress(body, state, workspace, store=store)
    evidence.extend(matrix_refs)
    from .period_coverage import progress as period_progress
    periods, period_refs = period_progress(body, body.get('comparisons', []), rows, workspace,
                                          loaded_plan=loaded_period_plan)
    evidence.extend(period_refs)
    return {'N':len(completed),'M':len(backtested),'R':len(reviewed),
            'minimum_candidates':contract['minimum_candidates'],
            'economic_review_rate':len(reviewed)/len(backtested) if backtested and not incomplete_campaigns else None,
            'research_ready':ready, 'reference_matrix_ready':matrix['ready'], 'reference_matrix':matrix,
            'ready':ready and matrix['ready'] and periods['ready'],
            'period_coverage_ready':periods['ready'], 'period_coverage':periods,
            'candidates':rows, 'unbound_results':incomplete_campaigns,
            **({'full_task_history':full_task_history, 'period_scope_ref':body['period_scope_ref']}
               if full_task_history is not None else {}),
            'evidence_refs':evidence}
