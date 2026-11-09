"""The evaluation code as it stood inline at 782981d73, kept verbatim as the oracle for the extraction.

Step 3a of the shared execution skeleton (docs/research-framework/execution-skeleton-evaluation-spec-20261109.md)
moved the campaign result fields and the ordinary trial judgment into named evaluators in
quant_research.core.evaluation. Between the marked lines below each body is the original text
(runner._run_campaign and continuity.execution.evaluate); only the surrounding function wraps
its free variables. tests/test_evaluators.py and tests/engineering/evaluator_replay.py require the
new evaluators to give exactly these outputs. Do not edit the marked bodies.
"""
from types import SimpleNamespace
import time

from quant_research.core.evaluation import block_evidence, paired_metrics
from quant_research.core.experiment import EvidenceError


def daily(table):
    f=table['daily_equity'].set_index('trade_date').sort_index()
    return f.daily_return


def campaign_interventions(c, b, details, *, stateful, comparison_protocol, item_id):
    """runner._run_campaign: the target intervention count and gate (stateful ledger checks omitted)."""
    experiment = SimpleNamespace(item_id=item_id)
    if stateful:
        interventions = 0
    # --- verbatim 782981d73 runner.py, from the elif ---
    elif 'formation_date' in c:
        cw=c.pivot(index='formation_date',columns='ts_code',values='target_weight').fillna(0)
        bw=b.pivot(index='formation_date',columns='ts_code',values='target_weight').fillna(0)
    else:cw,bw=c,b
    if not stateful:
        interventions=int(cw.sub(bw,fill_value=0).abs().sum(axis=1).reindex(details['decisions']).gt(1e-8).sum())
    if interventions<12 and comparison_protocol != 'descriptive_comparison_v1':
        raise EvidenceError('signal','fewer than 12 independent formation interventions',item=experiment.item_id,actual=interventions)
    # --- end verbatim ---
    return interventions


def campaign_result(accounts, *, interventions, comparison_protocol, details, stateful, delivery_spec=None,
                    base_daily=None, base_refs=None, base_equivalences=None, is_fire=False):
    """runner._run_campaign: the result dict from the comparisons to the FIRE household block."""
    experiment = SimpleNamespace(item_id='oracle', to_dict=lambda: {})
    adapter = SimpleNamespace(is_fire=is_fire)
    plan_id, refs, item_start = 'oracle', {}, time.perf_counter()
    base_daily = base_daily or {}
    # --- verbatim 782981d73 runner.py ---
    comparison=paired_metrics(daily(accounts['candidate']),daily(accounts['control']))
    cost_comparison=paired_metrics(daily(accounts['candidate_cost']),daily(accounts['control_cost']))
    delay_comparison=paired_metrics(daily(accounts['candidate_delay']),daily(accounts['control_delay']))
    reverse_comparison=paired_metrics(daily(accounts['candidate']),daily(accounts['reverse']))
    enough_blocks = len(daily(accounts['candidate'])) >= 60
    inference=(block_evidence(daily(accounts['candidate'])-daily(accounts['control']),block=20,draws=2000,seed=731)
        if enough_blocks or comparison_protocol != 'descriptive_comparison_v1'
        else {'status':'unavailable','reason':'Fewer than three 20-session blocks; no qualification evidence.'})
    windows=[]
    for year in sorted(daily(accounts['candidate']).index.year.unique()):
        a=daily(accounts['candidate']);v=daily(accounts['control']);m=a.index.year==year
        windows.append({'year':int(year),**(paired_metrics(a[m],v[m]) if int(m.sum()) >= 2
            else {'status':'unavailable','reason':'Fewer than two observations in this annual slice.'})})
    result={'item_id':experiment.item_id,'plan_id':plan_id,'design':experiment.to_dict(),'interventions':interventions,'accounts':refs,'comparison':comparison,
            'cost_comparison':cost_comparison,'delay_comparison':delay_comparison,'reverse_comparison':reverse_comparison,'inference':inference,'year_windows':windows,
            'status':'completed','deployment_allowed':False,'elapsed_seconds':time.perf_counter()-item_start}
    result['qualification'] = {'target_interventions_passed': interventions >= 12,
                              'minimum_interventions': 12, 'enough_inference_blocks': enough_blocks,
                              'comparison_protocol': comparison_protocol}
    absence = details.get('_implementation_check', {}).get('historical_absence')
    if absence:
        result['qualification'].update(original_required_participation_passed=False,
            historical_absent_required_instruments=absence['required_instruments'],
            historical_observation='Original participation requirement unmet in this period; descriptive supplement only.')
    if stateful:
        result['qualification']['target_interventions_status'] = 'unavailable_for_stateful_source_inputs'
    inactive_rule = details.get('_implementation_check', {}).get('historical_inactive_rule')
    if inactive_rule:
        if interventions != 0:
            raise EvidenceError('implementation', 'inactive rule unexpectedly has target interventions')
        result['qualification'].update(implementation_status='descriptive_not_activated',
            original_rule_implementation_passed=False, original_required_participation_passed=False,
            actual_rule_formations=0, ordinary_new_candidate_admission=False,
            scientific_qualification=False)
    if delivery_spec:
        result.update(delivery_comparison_id=delivery_spec['comparison_id'], base_accounts=base_refs,
            base_equivalences=base_equivalences,
            base_comparisons={role:paired_metrics(daily(accounts[role.removeprefix('base:')]),daily(table))
                              for role,table in base_daily.items()})
    if adapter.is_fire:
        result['household']={}
        for role in ['candidate_withdrawal','control_withdrawal','candidate_withdrawal_cost','control_withdrawal_cost']:
            frame=accounts[role]['daily_equity']
            result['household'][role]={'withdrawal_cny':float(frame.withdrawal_cny.sum()),'unmet_withdrawal_cny':float(frame.unmet_withdrawal_cny.sum()),'forced_sales':int(frame.forced_sale_count.sum()),'reserve_breaches':int(frame.reserve_breach.sum()),'terminal_nav':float(frame.nav_cny.iloc[-1]),'total_wealth':float(frame.total_wealth_cny.iloc[-1])}
    # --- end verbatim ---
    return result


CAMPAIGN_FIELDS = ('comparison', 'cost_comparison', 'delay_comparison', 'reverse_comparison', 'inference',
                   'year_windows', 'qualification', 'base_comparisons', 'household')


def benchmark_judgment(daily, request, providers, *, qualification_result=None, handoffs=None):
    """continuity.execution.evaluate: from the mandate checks to the status. The qualification
    provider returns ``qualification_result``; verified handoff references are appended to ``handoffs``."""
    from quant_research.continuity.execution import variants
    root = bundle = audits = workspace = None
    bundle = {'accounts': None}

    def provider_call(provider, payload, workspace):
        return qualification_result

    def verify_ref(ref, workspace):
        handoffs.append(ref)
    # --- verbatim 782981d73 continuity/execution.py ---
    m = request['mandate']; stat = m['statistics']; c = m['criteria']; checks = {}; comparisons = {}
    checks['enough_sessions'] = len(daily['candidate:normal']) >= stat['min_sessions']
    for role in m['benchmarks']:
        comparisons[role] = {}
        for variant in variants(request['execution']):
            pair = paired_metrics(daily['candidate:'+variant], daily[role+':'+variant])
            comparisons[role][variant] = pair
            if role == 'mechanism_control': continue
            prefix = role+':'+variant+':'
            checks[prefix+'return'] = pair['annual_return_gap'] >= (c['min_annual_return_gap'] if variant == 'normal' else c['min_stress_return_gap'])
            checks[prefix+'volatility'] = pair['volatility_increment'] <= c['max_volatility_increment']
            checks[prefix+'drawdown'] = pair['drawdown_increment'] <= c['max_drawdown_increment']
            if variant == 'normal':
                a,b = pair['candidate']['sharpe'],pair['control']['sharpe']
                checks[prefix+'sharpe'] = a is not None and b is not None and a-b >= c['min_sharpe_gap']
    for role in providers:
        if role.startswith('control:'):
            comparisons[role] = {variant:paired_metrics(daily['candidate:'+variant], daily[role+':'+variant])
                                 for variant in variants(request['execution'])}
    qualification = {'checks': {}, 'limitations': ['No frozen lane execution qualification provider'], 'eligible': False}
    if m.get('qualification') is not None:
        qualification = provider_call(m['qualification'], {**request, 'accounts_root': str(root),
            'accounts': bundle['accounts'], 'comparisons': comparisons, 'audits': audits}, workspace)
    required_checks = ['point_in_time', 'execution', 'capacity', 'risk_exposure', 'negative_controls', 'switching']
    if request['trial']['kind'] == 'confirmation': required_checks.append('shadow')
    for name in required_checks:
        checks['qualification:'+name] = qualification.get('checks', {}).get(name) is True
    for name, passed_check in qualification.get('checks', {}).items():
        checks['qualification:'+name] = passed_check is True
    if request['trial']['kind'] == 'confirmation' and m['purpose'] == 'research':
        for name in ['shadow', 'switching', 'rollback']:
            ref = qualification.get('handoff_refs', {}).get(name)
            checks['handoff:'+name] = ref is not None
            if ref is not None: verify_ref(ref, workspace)
    inference = {}
    if checks['enough_sessions']:
        for role in m['benchmarks']:
            if role == 'mechanism_control': continue
            evidence = block_evidence(daily['candidate:normal']-daily[role+':normal'],
                block=stat['block_sessions'], draws=stat['bootstrap_draws'], seed=731)
            # Fixed maximum number of confirmation looks across the whole lane
            # ledger. This is not a correction for all exploratory data mining.
            if request['trial']['kind'] == 'confirmation':
                evidence['sample_status'] = 'registered prospective window; validity still depends on lane PIT and frozen implementation'
                checks[role+':confirmation'] = evidence['one_sided_p'] <= stat['alpha']/stat['max_confirmations']
            inference[role] = evidence
    passed = all(checks.values())
    if not passed:
        if any(not v for k,v in checks.items() if k.startswith(('qualification:','handoff:'))): status = 'blocked_qualification'
        elif not checks['enough_sessions']: status = 'inconclusive'
        else: status = 'not_better'
    elif request['trial']['kind'] == 'confirmation':
        status = 'fixture_passed' if m['purpose'] == 'engineering_fixture' else 'review_ready'
    else:
        status = 'promising'
    # --- end verbatim ---
    return {'status': status, 'checks': checks, 'comparisons': comparisons, 'inference': inference,
            'qualification': qualification}
