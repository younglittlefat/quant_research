"""PROPOSAL ONLY: one archived Trend54 CID/2025, not a heterogeneous-lane switch.

Root must approve/install/test the accompanying exact PUBLIC edits first. This
module has no main, authority producer, source revision or automatic money call.
"""
from copy import deepcopy
from pathlib import Path
import pandas as pd
from .contracts import require, verify_ref, runtime_identity
from ..adapters.storage import read_json
from ..core.experiment import canonical_hash

CID = '24018fa58e898d6446064e586831ff8a5d356dcb2f492ea700ae04e6f2ee59cf'
WINDOW = {'start': '2025-01-02', 'end': '2025-12-31'}
BASELINE = '6123dcb0168529948d752b8df41ea87809d7172a3e01a2ce6c3308567c2319e8'
EDGE_SHA = 'bccb2b37a109dbacb918d18ef8873227418ca5546308be926560c3b5c458e518'
DEFINITIONS = ('I28-B01', 'I35-B02', 'I40-02')
MODES = ('raw', 'scaled', 'equal_raw', 'equal_scaled')
VARIANTS = (('normal', 1., 1), ('cost', 2., 1), ('delay', 1., 2))
TABLES = ['daily_account', 'fills', 'positions', 'targets', 'corporate_actions',
          'decisions', 'execution_contract', 'daily_equity']


def _read(ref, workspace, *, require_bytes=True):
    path = verify_ref(ref, workspace)
    require((not require_bytes and 'bytes' not in ref) or (type(ref.get('bytes')) is int and path.stat().st_size == ref['bytes']),
            'original42 requires complete file SHA and bytes')
    return read_json(path)


def roles():
    directions = [d+'__'+m for d in DEFINITIONS for m in MODES]+['base', 'cash']
    return [d+':'+v for d in directions for v, _, _ in VARIANTS]


def pairs():
    result = {}
    for definition in DEFINITIONS:
        for mode in ('raw', 'scaled'):
            for variant, _, _ in VARIANTS:
                candidate = definition+'__'+mode+':'+variant
                result[candidate+'/Base'] = [candidate, 'base:'+variant]
                result[candidate+'/equal_gross'] = [candidate, definition+'__equal_'+mode+':'+variant]
    return result


def contract(ref, workspace):
    c = _read(ref, workspace)
    require(c['schema'] == 'Root_Trend54_original42_2025_descriptive_contract_v1' and
            c['author'] == '/root' and c['Root_explicit_exact_original42_descriptive_contract_adopted'] is True,
            'Root has not adopted the exact original42 contract')
    require(c['candidate_id'] == CID and c['window'] == WINDOW and c['cohort'] == 'cash_start_2025' and
            c['initial_cash'] == 100000. and c['accounting_marks'] == 243 and c['return_sessions'] == 242,
            'original42 cell or evaluation convention differs')
    require(c['scientific_promotion'] is c['deployment_allowed'] is False and
            c['ordinary_same_sources_gate_relaxed'] is False and
            c['original_implementation_declaration_passed'] is False and
            c['implementation_observation'] == 'not_declared_in_original_NI', 'descriptive boundary differs')
    require(c['baseline_Pure_ref']['sha256'] == BASELINE and c['baseline_Pure_ref']['bytes'] == 723848 and
            c['original_edges_ref']['sha256'] == EDGE_SHA, 'wrong original42 lineage')
    require(c['original_contract_ref']['sha256'] == '26f8d2974b2058229fa05cc1023e6ef02f5c1e5c1ee7843bf24f4717b9b9a625',
            'original criteria and statistics contract differs')
    _read(c['original_contract_ref'], workspace)
    old = _read(c['baseline_Pure_ref'], workspace)
    current = _read(c['current_Pure_ref'], workspace)
    archive = _read(c['current_Pure_archive_ref'], workspace)
    require(archive['status'] == 'passed' and archive['proof_ref']['sha256'] == c['current_Pure_ref']['sha256'] and
            Path(archive['proof_ref']['path']).resolve() == Path(c['current_Pure_ref']['path']).resolve(),
            'current Pure must have an actual independent archive')
    edges = _read(c['original_edges_ref'], workspace)
    require(len(edges['original_check_rows']) == 18 and len(edges['paired_edges']) == 36,
            'original comparison edges differ')
    require([(r['candidate'], r['reference']) for r in edges['paired_edges']] ==
            [tuple(v) for v in pairs().values()], 'original explicit pair order differs')
    require(c['original_runtime_ref']['sha256'] == '48c33d85c133f82660345b2f7859bde91ff1bbdcf54567152e1a034e7888b5fc',
            'wrong original observed calendar')
    dates = _read(c['original_runtime_ref'], workspace)['dates']
    require(c['sessions'] == [d for d in dates if WINDOW['start'] <= d <= WINDOW['end']] and
            len(c['sessions']) == 243, 'wrong original 243-mark calendar')
    expected = roles()
    def index(value):
        rows = value['jobs']; keys = [r['direction']+':'+r['variant'] for r in rows]
        require(keys == expected and len(set(keys)) == 42, 'original42 job order differs')
        return {k:r for k,r in zip(keys, rows)}
    originals, jobs = index(old), index(current)
    require(current['candidate_id'] == CID and current['window'] == WINDOW and
            current['marks'] == 243 and current['return_sessions'] == 242 and
            current['fixed_selected'] == old['fixed_selected'] and
            current['financial_calls'] == current['accounts_replayed'] == 0 and
            current['actual_saved_current_context']['actual_current_Source_version'] == c['Source_version'],
            'not current original42 Pure')
    for role, row in jobs.items():
        identity, original = row['prepared_identity'], originals[role]['prepared_identity']
        require(canonical_hash(identity) == row['prepared_account_id'] and row['executed'] is False,
                'current prepared address differs', role=role)
        require({k:v for k,v in identity.items() if k != 'computation_files'} ==
                {k:v for k,v in original.items() if k != 'computation_files'},
                'original economic NI changed', role=role)
        require(identity['computation_files'] == {**runtime_identity(), 'provider': original['computation_files']['provider']},
                'current full runtime plus exact role provider required', role=role)
        require('implementation_check' not in identity, 'this finite missing-declaration policy is inapplicable')
    # Actual market-input QA is separate from structural Pure and is never
    # generated by this module. No second implementation-approval form exists.
    bridge = _read(c['Root_per_job_execution_comparability_ref'], workspace)
    addresses = {k:v['prepared_account_id'] for k,v in jobs.items()}
    require(bridge['author'] == '/root' and bridge['candidate_id'] == CID and bridge['window'] == WINDOW and
            bridge['role_account_ids'] == addresses and bridge['Root_actual_original_evidence_read'] is True,
            'market-input QA is not bound to all actual role NIs')
    require(bridge['same_cohort_cash_units_cost_delay_and_frozen_market_inputs_accepted'] is True and
            bridge['Sources_are_equal'] is False and bridge['engine_names_are_equal'] is False,
            'different market/policy provenance must remain explicit')
    return c, current, jobs


def validate_spec(spec, workspace):
    c, current, jobs = contract(spec['trend54_original42_ref'], workspace)
    require(spec['kind'] == 'campaign' and spec['candidate_id'] == CID and spec['window'] == WINDOW and
            spec['initial_cash'] == 100000. and set(spec['accounts']) == set(roles()) and
            spec['account_job_order'] == roles() and
            spec['pairs'] == pairs() and spec['required_tables'] == TABLES, 'original42 spec changed')
    for role, row in spec['accounts'].items():
        require(row['identity'] == jobs[role]['prepared_identity'] and
                row['account_id'] == jobs[role]['prepared_account_id'], 'registered role NI differs', role=role)
    from ..runner import frame_identity
    calendar = frame_identity(pd.DataFrame({'trade_date':pd.DatetimeIndex(spec['sessions'])}))
    require(spec['sessions'] == c['sessions'] and all(row['prepared_identity']['execution_session']['calendar'] == calendar
            for row in jobs.values()), 'exact original full calendar differs')
    return c


def comparison_spec(state, plan_ref, workload_ref, account_root, workspace):
    from .campaign_delivery import verify_contract
    from .delivery import candidate_identity
    plan = _read(plan_ref, workspace, require_bytes=False); workload = _read(workload_ref, workspace, require_bytes=False)
    mandate = verify_contract(state, plan)
    c, current, jobs = contract(plan['trend54_original42_ref'], workspace)
    original_base = _read(c['original_Base_provider_ref'], workspace)
    require(c['original_Base_provider_ref']['sha256'] == 'c86f925861c6aee712ac6ddfb7a0063b43311b4edb60999104895646c152e4a6' and
            original_base == mandate['benchmarks'][mandate['target']], 'the actual deployed Base provider changed')
    require(len(plan['experiments']) == 1 and candidate_identity(plan['experiments'][0]) == CID and
            plan['comparison_protocol'] == 'descriptive_comparison_v1' and plan['lane'] == 'trend_following',
            'original42 cannot add candidates or alter the ordinary protocol')
    item = plan['experiments'][0]; binding = plan['delivery_contract']; plan_id = canonical_hash(plan)
    require(c['Source_version'] == state['active_version'] and c['mandate_sha256'] == binding['mandate_sha256'] and
            workload['plan_id'] == plan_id and workload['item_id'] == item['item_id'] and
            workload['base_accounts'] == {} and workload['base_equivalences'] == {}, 'original42 workload differs')
    expected_jobs = [[role, row['direction'], row['cost'], row['delay'], False] for role,row in jobs.items()]
    require(plan['account_jobs'] == expected_jobs and binding['sessions'] == c['sessions'] and
            binding['required_tables'] == TABLES and mandate['execution']['initial_cash'] == 100000.,
            'original42 frozen account jobs or calendar differ')
    spec = {'kind':'campaign', 'comparison_id':'campaign:'+plan_id+':'+item['item_id'],
        'mandate_sha256':binding['mandate_sha256'], 'campaign_id':plan_id, 'item_id':item['item_id'],
        'plan_ref':plan_ref, 'workload_ref':workload_ref, 'candidate_id':CID,
        'formula_key':item['formula_key'], 'name':item['mechanism'],
        'provider_id':canonical_hash({r:j['prepared_identity']['computation_files']['provider'] for r,j in jobs.items()}),
        'account_root':str(Path(account_root).resolve()), 'accounts':deepcopy(workload['native_accounts']),
        'account_job_order':roles(),
        'candidate_role':'I28-B01__raw:normal',
        'candidate_accounts':[r for r in roles() if r.split(':')[0].split('__')[-1] in ('raw','scaled')],
        'base_role':binding['base_role'], 'pairs':pairs(), 'window':WINDOW,
        'sessions':binding['sessions'], 'required_tables':TABLES, 'initial_cash':100000.,
        'result_path':workload['result_path'], 'trend54_original42_ref':plan['trend54_original42_ref']}
    validate_spec(spec, workspace)
    return spec


def validate_inventory(spec, body, state, workspace):
    from .period_coverage import supplement_admission
    from .session import validate_representative
    c = validate_spec(spec, workspace)
    plan = _read(spec['plan_ref'], workspace, require_bytes=False)
    require(body['scope'] == 'historical_supplement' and body['lane'] == 'trend_following' and
            c['run_id'] == body['run_id'] and c['started_at'] == body['started_at'], 'not this original task')
    require(c['historical_supplement'] == plan['historical_supplement'] ==
            supplement_admission(plan['experiments'], body, workspace), 'original supplement admission differs')
    require(state['active_version'] == c['Source_version'] and
            state['versions'][state['active_version']]['sha256'] == c['mandate_sha256'], 'current Source differs')
    representative_roles = {'HistoricalPublicAccount':'I28-B01__raw:normal', 'PeriodTrend':'base:normal'}
    require(set(c['current_representatives']) == set(representative_roles), 'both actual engines need current seven steps')
    for engine, role in representative_roles.items():
        receipt = validate_representative(c['current_representatives'][engine], workspace)
        identity = spec['accounts'][role]['identity']
        require(receipt['adapter_engine'] == engine and receipt['initial_cash'] == 100000. and
                any(r['identity'] == identity and r['account_id'] == canonical_hash(identity)
                    for r in receipt['account_refs']), 'current seven-step account must bind its exact role NI')
    require(body['validation_ref'] == c['current_representatives']['PeriodTrend'], 'original Base validation link differs')
    # Root explicitly chose historical description with the absent original
    # declaration unresolved. No NI is edited/passed and no extra approval form
    # is requested; the ordinary implementation branch stays unchanged.


def pair_inputs(spec, key, a, b, workspace):
    validate_spec(spec, workspace)
    candidate, reference = pairs()[key]
    ia, ib = (spec['accounts'][r]['identity'] for r in (candidate, reference))
    require(a.index.equals(b.index) and a.index.equals(pd.DatetimeIndex(spec['sessions'])),
            'original42 pair calendars differ')
    require(all(ia.get(k) == ib.get(k) for k in ('initial_cash','cost','delay','withdrawal','account_window')),
            'original42 common execution terms differ')
    # Sources, engine, session and full computation remain exact *per role*;
    # different policy/market identities are never certified equal.
    a, b = a.iloc[1:], b.iloc[1:]
    require(len(a) == len(b) == 242, 'original return convention differs')
    return a, b


def validate_final(spec, result, workspace):
    validate_spec(spec, workspace)
    require(result['formal_eligible'] is result['deployment_allowed'] is result['scientific_promotion'] is False and
            result['original_implementation_declaration_passed'] is False and
            result['implementation_observation'] == 'not_declared_in_original_NI',
            'original descriptive or implementation boundary erased')


def execute_registered42(ledger, spec, prepared_by_direction, cache, events, *,
                         shared_cache=None, Root_money_authorized=False):
    from .trend54_original42_pool import execute_registered42_pool
    return execute_registered42_pool(
        ledger, spec, prepared_by_direction, cache, events,
        shared_cache=shared_cache, Root_money_authorized=Root_money_authorized)

def read_saved42(spec, prepared_by_direction, store, original, *, Root_saved_N_authorized=False,
                 Root_actual_first_money_read_token=None):
    """Saved-only numeric segment, called only after Root's real money read token.

    Root caller supplies the SHA-mounted original module used by the provider;
    never call its execute/main. No replay or selection is performed here.
    """
    from ..adapters.storage import file_hash
    require(Root_saved_N_authorized is True and
            Root_actual_first_money_read_token == 'Root-read-Trend54-original42-2025-money',
            'default STOP: Root actual money read and saved-numeric request are required')
    require(file_hash(original.__file__) == '0a0c20e287c25e498a9f8b9f8a19bf567046e29347b7093ccac5295281caec20',
            'original describe/evaluation module differs')
    c = validate_spec(spec, Path.cwd())
    decoded = {}; descriptions = {}; curves = {}; audits = {}
    for role in roles():
        row = spec['accounts'][role]; aid = row['account_id']
        if aid not in decoded:
            decoded[aid] = store.load_account(aid, row['identity'], required=True)
        tables, manifest = decoded[aid]
        require(set(tables) == set(TABLES) and manifest['identity'] == row['identity'], 'saved full account differs')
        p = prepared_by_direction[role.rsplit(':', 1)[0]]
        audit = p['adapter'].audit(tables, p['targets'], row['identity']['cost'])
        require(audit == manifest['audit'] and audit['status'] == 'passed', 'own original market audit differs', role=role)
        descriptions[role], curves[role] = original.describe(tables)
        audits[role] = audit
        require(len(tables['daily_equity']) == 243 and len(curves[role]) == 242, 'marks and returns differ')
    paired = {k:original.paired_metrics(curves[a], curves[b]) for k,(a,b) in pairs().items()}
    # Exact original execute219-237 arithmetic, applied only to saved curves.
    original_contract = _read(c['original_contract_ref'], Path.cwd())
    scales = dict(_read(c['baseline_Pure_ref'], Path.cwd())['fixed_selected'])
    checks = []
    for definition in DEFINITIONS:
        for mode in ('raw', 'scaled'):
            for variant, _, _ in VARIANTS:
                role = definition+'__'+mode+':'+variant
                a = curves[role]; b = curves['base:'+variant]
                pair = paired[role+'/Base']; control_pair = paired[role+'/equal_gross']
                es = lambda s: float(-s[s <= s.quantile(.05)].mean())
                crit = original_contract['criteria']; pm = pair['candidate']; bm = pair['control']
                gates = dict(return_gap=pair['annual_return_gap'] >= crit['min_annual_return_gap' if variant == 'normal' else 'min_stress_return_gap'],
                    volatility=pair['volatility_increment'] <= crit['max_volatility_increment'],
                    drawdown=pair['drawdown_increment'] <= crit['max_drawdown_increment'],
                    sharpe=(pm['sharpe'] is not None and bm['sharpe'] is not None and pm['sharpe']-bm['sharpe'] >= crit['min_sharpe_gap']) if variant == 'normal' else True,
                    cash=pm['total_return'] > 0, equal_gross=control_pair['annual_return_gap'] > 0, es95=es(a) <= 1.05*es(b))
                checks.append(dict(definition_id=definition, mode=mode, window_id='cash_start_2025', variant=variant,
                    initial_cash=100000., scale=scales[definition] if mode == 'scaled' else 1., **pm,
                    base_total_return=bm['total_return'], base_annual_return=bm['annual_return'],
                    base_volatility=bm['annual_volatility'], base_drawdown=bm['max_drawdown'],
                    annual_return_gap=pair['annual_return_gap'], volatility_increment=pair['volatility_increment'],
                    drawdown_increment=pair['drawdown_increment'], equal_gross_annual_gap=control_pair['annual_return_gap'],
                    candidate_es95=es(a), base_es95=es(b), fees_cny=descriptions[role]['fees_cny'],
                    gates=gates, all_tested_gates_pass=all(gates.values()), formal_eligible=False,
                    paired_block_evidence=original.block_evidence(a-b, block=original_contract['statistics']['block_sessions'],
                        draws=original_contract['statistics']['bootstrap_draws'], seed=731) if variant == 'normal' else None))
    return {'account_descriptions':descriptions, 'comparisons':paired, 'original_checks':checks, 'audits':audits,
        'accounting_marks':243, 'return_sessions':242, 'decoded_unique_accounts':len(decoded),
        'original_implementation_declaration_passed':False,
        'implementation_observation':'not_declared_in_original_NI',
        'formal_eligible':False, 'deployment_allowed':False, 'scientific_promotion':False,
        'original_criteria_and_statistics_ref':c['original_contract_ref']}
