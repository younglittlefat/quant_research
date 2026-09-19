"""Evidence checks for one research round; execution and qualification stay lane-owned."""
from pathlib import Path
import math
import re

import pandas as pd

from .contracts import require, verify_ref
from ..adapters.storage import RunStore, file_hash, read_json, write_json
from ..core.evaluation import paired_metrics
from ..core.experiment import canonical_hash, EvidenceError


COMPLETION_CONTRACT = {'version': 1, 'minimum_candidates': 5, 'economic_review': 'all_backtested'}
ANALYSIS_FIELDS = ('hypothesis', 'pnl_drivers', 'risk_and_regimes', 'cost_and_exposure',
                   'controls_and_qualification', 'decision')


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


def inspect_accounts(spec):
    """A saved candidate account enters the review denominator even after interruption."""
    store = RunStore(spec['account_root']); daily = {}; refs = []; missing = []; errors = []
    observed_candidate = False
    for role,row in spec['accounts'].items():
        manifest_path = store.root/'accounts'/row['account_id']/'manifest.json'
        if not manifest_path.exists():
            missing.append(role); continue
        if role.startswith(spec['candidate_role']+':'):
            observed_candidate = True
        try:
            tables, manifest = store.load_account(row['account_id'], row['identity'], required=True)
            require(manifest['audit'].get('status') == 'passed', 'account audit failed', role=role)
            frame = tables['daily_equity'].copy()
            frame['trade_date'] = pd.to_datetime(frame.trade_date)
            require(frame.trade_date.is_unique and frame.trade_date.is_monotonic_increasing,
                    'account calendar is not unique and ordered', role=role)
            values = frame.set_index('trade_date').daily_return
            require(len(values) >= 2 and values.notna().all() and
                    all(math.isfinite(float(v)) and float(v) >= -1 for v in values),
                    'account return series is invalid', role=role)
            require(values.index[0].date() >= pd.Timestamp(spec['window']['start']).date() and
                    values.index[-1].date() <= pd.Timestamp(spec['window']['end']).date(),
                    'account leaves frozen cohort', role=role)
            daily[role] = values
            refs.append({'path': str(manifest_path), 'sha256': file_hash(manifest_path)})
            refs.extend({'path':str(manifest_path.parent/info['file']), 'sha256':info['sha256']}
                        for info in manifest['tables'].values())
        except (EvidenceError, KeyError, ValueError, OSError) as exc:
            errors.append({'role': role, 'reason': str(exc)})
    comparisons = {}; cohorts = {}
    for key,(candidate,base) in spec['pairs'].items():
        if candidate not in daily or base not in daily:
            continue
        a,b = daily[candidate],daily[base]
        ia,ib = spec['accounts'][candidate]['identity'],spec['accounts'][base]['identity']
        if not a.index.equals(b.index) or any(ia.get(k) != ib.get(k)
                for k in ('sources','engine','initial_cash','cost','delay','withdrawal','execution_session')):
            errors.append({'role': key, 'reason': 'candidate and comparison conditions differ'}); continue
        comparisons[key] = paired_metrics(a,b)
        cohorts[key] = {'start': str(a.index[0].date()), 'end': str(a.index[-1].date()),
                        'sessions': len(a), 'initial_cash': spec['initial_cash']}
    complete = not missing and not errors and set(comparisons) == set(spec['pairs'])
    return {'backtested': observed_candidate, 'complete': complete, 'missing_roles': missing,
            'errors': errors, 'comparisons': comparisons, 'cohorts': cohorts, 'account_refs': refs}


def build_review(spec, *, report_ref, analysis, evidence_refs, output, workspace):
    """Bind researcher-written analysis to recomputed account metrics, without rerunning trading."""
    require(set(analysis) == set(ANALYSIS_FIELDS) and all(isinstance(v,str) and v.strip()
            for v in analysis.values()), 'economic review needs six substantive analysis sections')
    require(evidence_refs, 'economic analysis requires detailed evidence references')
    report = verify_ref(report_ref, workspace)
    require(Path(report_ref['path']).suffix.lower() == '.md' and report.read_text(encoding='utf-8').strip(),
            'economic review needs a readable report')
    for ref in evidence_refs: verify_ref(ref, workspace)
    observed = inspect_accounts(spec)
    require(observed['backtested'], 'no candidate accounts to review')
    value = {'trial_id': spec.get('trial_id'), 'candidate_id': spec['candidate_id'],
             'comparison_sha256': canonical_hash(spec), 'report_ref': report_ref,
             'analysis': analysis, 'evidence_refs': evidence_refs, **observed}
    write_json(output, value)
    return {'path': str(Path(output).resolve()), 'sha256': file_hash(output)}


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
    for r in review['evidence_refs']: verify_ref(r, workspace)
    for field in ('backtested','complete','missing_roles','errors','comparisons','cohorts','account_refs'):
        require(review.get(field) == observed[field], 'economic review differs from actual accounts', field=field)
    return [ref, review['report_ref'], *review['evidence_refs'], *observed['account_refs']]


def progress(body, state, workspace):
    rows = []; evidence = []; backtested = set(); completed = set(); reviewed = set()
    formula_owners = {}; provider_owners = {}; incomplete_campaigns = []
    for spec in body.get('comparisons', []):
        trial = state['trials'].get(spec.get('trial_id'))
        require(trial and trial['plan_hash'] == spec['plan_hash'], 'registered comparison plan changed')
        current = comparison_spec(state, spec['trial_id'], spec['account_root'], spec['accounts'], spec['candidate_role'])
        require(current == spec, 'registered comparison differs from frozen trial')
        cid = spec['candidate_id']
        # Exact formula keys also deduplicate variations in descriptive whitespace or names.
        formula_owner = formula_owners.get(spec['formula_key'])
        provider_owner = provider_owners.get(spec['provider_id'])
        require(not formula_owner or not provider_owner or formula_owner == provider_owner,
                'candidate identities conflict; reconcile formula and provider ownership')
        cid = formula_owner or provider_owner or cid
        formula_owners[spec['formula_key']] = provider_owners[spec['provider_id']] = cid
        observed = inspect_accounts(spec)
        review_refs = [d['economic_review_ref'] for d in body['deliveries']
                       if d.get('trial_id') == spec['trial_id'] and d.get('economic_review_ref')]
        is_reviewed = False; review_errors = []
        for ref in review_refs:
            try:
                evidence.extend(verify_review(ref,spec,observed,workspace)); is_reviewed = True
            except (EvidenceError,KeyError,ValueError,OSError) as exc:
                review_errors.append(str(exc))
        if observed['backtested']: backtested.add(cid)
        valid = observed['complete'] and trial['status'] == 'completed'
        finding = trial.get('outcome', {}).get('finding', {})
        if valid:
            try:
                if trial.get('evaluation_ref'):
                    evaluation = read_json(verify_ref(trial['evaluation_ref'], workspace))
                    bundle_path = Path(spec['account_root'])/'accounts.json'
                    require(file_hash(bundle_path) == evaluation['accounts_sha256'] and
                            evaluation['plan_hash'] == trial['plan_hash'], 'fixed account evaluation changed')
                    final_refs = read_json(bundle_path)['accounts']
                else:
                    require(finding.get('comparison_protocol') == 'descriptive_comparison_v1' and
                            finding.get('plan_hash') == trial['plan_hash'] and
                            finding.get('descriptive_comparison_complete') is True,
                            'no complete frozen descriptive evaluation')
                    final_refs = finding['account_refs']
                require(set(final_refs) == set(spec['accounts']), 'evaluated account inventory differs')
                for role,ref in final_refs.items():
                    require(ref['account_id'] == spec['accounts'][role]['account_id'] and
                            ref['manifest_sha256'] == file_hash(Path(spec['account_root'])/'accounts'/ref['account_id']/'manifest.json'),
                            'account changed since fixed native audit', role=role)
            except (EvidenceError, KeyError, ValueError, OSError) as exc:
                valid = False; observed['errors'].append({'reason':str(exc)})
        if finding.get('required_sleeve_participation'):
            valid = valid and all(v['passed'] for v in finding['required_sleeve_participation'].values())
        rows.append({'trial_id': spec['trial_id'], 'candidate_id': cid, 'name': spec['name'],
                     'backtested': observed['backtested'], 'comparable': valid,
                     'economic_review': is_reviewed, 'missing_roles': observed['missing_roles'],
                     'errors': observed['errors']+review_errors, 'cohorts': observed['cohorts'],
                     'comparisons': observed['comparisons']})
    # All backtested attempts of a repeated candidate must be explained, not only its best attempt.
    completed = {cid for cid in backtested if all(r['comparable'] for r in rows if r['candidate_id'] == cid)}
    reviewed = {cid for cid in backtested if all(r['economic_review'] for r in rows
                if r['candidate_id'] == cid and r['backtested'])}
    known_trials = {r['trial_id'] for r in rows}
    for key,t in state['trials'].items():
        if t.get('planned_at','') >= body['started_at'] and t.get('experiment') and key not in known_trials:
            if t.get('evaluation_ref') or t.get('outcome',{}).get('finding',{}).get('development_accounts',0):
                incomplete_campaigns.append({'trial_id':key,'reason':'economic result has no registered comparison'})
    for registered in body.get('campaigns', []):
        plan = read_json(verify_ref(registered['plan_ref'], workspace))
        # A campaign must link each item to a formally registered, evidence-checked comparison.
        linked = registered.get('trial_ids', {})
        for item in plan['experiments']:
            if linked.get(item['item_id']) not in known_trials:
                incomplete_campaigns.append({'campaign_item':item['item_id'],
                    'reason':'campaign item lacks a frozen Base/trial comparison binding'})
    contract = body.get('completion_contract', COMPLETION_CONTRACT)
    ready = (len(completed) >= contract['minimum_candidates'] and bool(backtested) and
             reviewed == backtested and not incomplete_campaigns)
    return {'N':len(completed),'M':len(backtested),'R':len(reviewed),
            'minimum_candidates':contract['minimum_candidates'],
            'economic_review_rate':len(reviewed)/len(backtested) if backtested and not incomplete_campaigns else None,
            'ready':ready, 'candidates':rows, 'unbound_results':incomplete_campaigns,
            'evidence_refs':evidence}
