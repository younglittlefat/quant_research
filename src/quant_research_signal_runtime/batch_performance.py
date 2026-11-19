"""Read-only workload forecasts and observed account reuse for a frozen role batch."""
from collections import Counter
from pathlib import Path

from quant_research.adapters.research_efficiency import candidate_checkpoint
from quant_research.adapters.storage import ResearchTiming
from quant_research.continuity.execution import variants
from quant_research.core.experiment import EvidenceError, canonical_hash


def workload(config, manifest, mandate):
    release = manifest['source_release']
    release_sha = canonical_hash(release)
    scenarios = variants(mandate['execution'])
    groups, versions, requests, known = {}, {}, 0, set()
    mode, total_roles, withdrawals = {}, 0, set()
    for item, spec in config['items'].items():
        declaration = spec['provider_input']
        groups[item] = {}
        for cohort, roles in manifest['items'][item]['providers'].items():
            inputs = declaration.get('cohorts', {}).get(cohort, {})
            native = inputs.get('native_base_ref')
            binding = declaration.get('deployed_base') or inputs.get('deployed_base') or {}
            ref = native or binding.get('manifest_ref') or binding.get('source_ref')
            version = ref.get('sha256') if isinstance(ref, dict) else None
            versions.setdefault(item, {})[cohort] = version
            mode.setdefault(item, {})[cohort] = 'frozen_stream' if native else 'provider_preparation'
            if spec['provider_module'] == 'quant_research_signal_runtime.fire_provider':
                from .fire_provider import SignalFire
                try:
                    jobs = SignalFire.required_account_jobs(roles, scenarios)
                except EvidenceError:
                    return {'estimated_unique_base_accounts': None, 'forecast_status': 'unresolved_FIRE_scenarios',
                            'release_sha256': release_sha}
                base_jobs = [job for job in jobs if job[1] == manifest['target']]
                total_roles += len(jobs)
            else:
                total_roles += len(roles)*len(scenarios)
                base_jobs = [(name, manifest['target'], cost, delay, False)
                             for name, (cost, delay) in scenarios.items()]
            withdrawals.update(job[0].rsplit(':',1)[-1] for job in base_jobs if job[-1])
            requests += len(base_jobs)
            # Legacy experiment-selected routes have no candidate-independent forecast.
            if not version or (declaration.get('deployed_base') and binding.get('schema') != 'trend_deployed_base_v1'):
                groups[item][cohort] = None
                continue
            group = canonical_hash({'binding': binding, 'native': native, 'config': inputs.get('base_config'),
                'market': inputs.get('snapshot_root'), 'sources': declaration.get('source_refs'),
                'capital': declaration['scope'].get('initial_cash'), 'cohort': cohort,
                'window': manifest['windows'][cohort], 'execution': mandate['execution'],
                'module': spec['provider_module'], 'release': release_sha,
                'account_cache': config['account_cache']})
            groups[item][cohort] = group
            known.update((group, cost, delay, withdrawal) for _, _, cost, delay, withdrawal in base_jobs)
    complete = all(g for cs in groups.values() for g in cs.values())
    return {'release_commit': release.get('commit'), 'release_sha256': release_sha, 'base_versions': versions, 'signal_input_mode': mode, 'base_groups': groups,
            'execution_scenarios': scenarios, 'native_role_visits': total_roles, 'base_role_visits': requests,
            'withdrawal_scenarios': sorted(withdrawals),
            'cohorts': manifest['windows'], 'estimated_unique_base_accounts': len(known) if complete else None,
            'scope': 'Declared Base demand on an empty account cache. Actual financial identities are bound before replay.'}


def journal(body, workspace):
    root = Path(workspace)/'artifacts'/'research-sessions'/body['run_id']
    return ResearchTiming(root/'candidate-performance.jsonl', run_id=body['run_id'], lane=body['lane'],
                          session_path=str(root/'session.json'))


def observe_candidate(timer, plan_sha, target, key, results, phases, checkpoint, trading_days):
    for result in results or ():
        if result.get('status') != 'completed':
            continue
        accounts = result.get('accounts', {})
        origins = {}
        for ref in [*accounts.values(), *result.get('base_accounts', {}).values()]:
            # Several role labels can share one account. Preserve its actual first computation.
            aid = ref['account_id']
            origin = 'verified_checkpoint' if checkpoint else ref.get('cache_origin')
            if aid not in origins or origin == 'computed':
                origins[aid] = origin
        counts = Counter(origins.values())
        reused = sum(counts[name] for name in ('run','shared','verified_checkpoint'))
        base = {role: {'account_id':ref['account_id'], 'origin':origins[ref['account_id']]}
                for role,ref in accounts.items() if role.startswith(target+':')}
        timer.event('candidate_performance', plan_sha256=plan_sha, item_id=key[0], cohort=key[1],
                    wall_seconds=sum(phases.values()), phase_seconds=phases, computed=counts['computed'], reused=reused,
                    unknown_origin=len(origins)-counts['computed']-reused, base_accounts=base,
                    account_days=len(origins)*trading_days)


def report(timer):
    if not timer.path.is_file():
        return None
    try:
        return candidate_checkpoint(timer._read_events())
    except OSError:
        return None
