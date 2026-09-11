"""Bind the admitted source/account bridge into the existing fixed evaluator."""
import copy
from pathlib import Path
import time

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import RunStore, read_json, write_json, file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity.contracts import verify_ref, validate_mandate
from quant_research.continuity.execution import prepare, account_request
from quant_research.core.experiment import canonical_hash
from quant_research.runner import execute_account

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT/'artifacts/trend-continuous-v1'
TRIAL = 'TREND-PROVIDER-ADMISSION-16'


def ref(path):
    return {'path': str(Path(path).resolve()), 'sha256': file_hash(path)}


def proposed_mandate(old):
    latest = read_json(OUT/'execution-admission-latest.json')
    gate = read_json(verify_ref(latest['admission_ref'], ROOT))
    assert gate['status'] == 'passed' and gate['candidate_designs'] == 0
    root = Path(latest['accounts_root'])
    config = {'admission_ref': latest['admission_ref'], 'mode': 'native',
        'account_code_ref': next(r for r in gate['account_code_refs'] if Path(r['path']).name == 'trend_account.py'),
        'base_accounts': {variant: {p.stem: ref(p) for p in sorted((root/('new-'+variant)).glob('*.parquet'))}
                          for variant in ['normal', 'cost', 'delay']}}
    mandate = copy.deepcopy(old)
    provider = {'entrypoint': ref(ROOT/'tools/trend_provider.py'), 'function': 'prepare',
        'config': config, 'dependencies': [config['account_code_ref']],
        'strategy_id': 'trend_current_default_family_mix',
        'reference_refs': old['benchmarks']['deployed']['reference_refs'] + [latest['admission_ref'],
            ref(root/'old-parity.json'), ref(OUT/'current-base-latest.json')]}
    mandate['benchmarks'] = {'deployed': provider}
    mandate['qualification'] = {'entrypoint': ref(ROOT/'tools/trend_qualification.py'),
        'function': 'qualify', 'config': {}, 'dependencies': []}
    capital = read_json(OUT/'capital-data-availability.json')
    excluded = [r['symbol'] for r in capital if r['initial_lot_cny'] > old['execution']['initial_cash']]
    mandate['constraints']['assets'] = [s for s in gate['ready_symbols'] if s not in excluded]
    mandate['constraints']['capital_excluded_assets'] = excluded
    mandate['constraints']['universe_policy'] = 'Only the completed pre-design source transports and affordable initial lots. Two bond ETFs exceeding the actual 10000-CNY capital are excluded. Current deployed recipe and ordered 20-ETF pool remain bound to native accounts. Never fill prelisting prices.'
    mandate['execution']['recovery_boundary'] = gate['scope']
    mandate['data_admission_ref'] = latest['admission_ref']
    mandate['capital_availability_ref'] = ref(OUT/'capital-data-availability.json')
    mandate['development_power_method'] = 'Frozen before first candidate: nonoverlapping 20-session paired-return block means, normal planning approximation at 1pp annual effect, alpha .05, target .8. Effective block requires mean absolute active NAV exposure >=2%; >=12 blocks. All history exposed.'
    assert mandate['criteria'] == old['criteria'] and mandate['statistics'] == old['statistics']
    validate_mandate(mandate, ROOT)
    return mandate


def main():
    ledger = MySQLResearchLedger('trend_following', workspace=ROOT)
    state = ledger.status()['state']
    if TRIAL in state['trials'] and state['trials'][TRIAL]['status'] == 'completed':
        print('Already admitted; no duplicate trial.')
        return
    mandate = proposed_mandate(ledger.mandate(state))
    proposed = OUT/'mandate-v2.json'
    write_json(proposed, mandate)
    ledger.plan({'trial_id': TRIAL, 'direction_id': 'trend-source-base-admission',
        'kind': 'diagnostic', 'stage': 'base_reconciliation',
        'window': {'start': '2020-08-13', 'end': '2026-09-08'},
        'expected': 'All three stateful Base variants pass the fixed adapter/RunStore boundary on the admitted source identity with unaffordable bond lots excluded.',
        'falsifier': 'Changed account, source, calendar, lot/cash audit or provider contract blocks the mandate update.',
        'resources': {'seconds': 1200., 'data_calls': 0, 'storage_bytes': 134217728},
        'memory_application': 'Preserve all 15 source plans, failed attempts and current Base identity; original outcomes remain archived.',
        'diagnostic_question': 'Can the fixed evaluator consume the complete admitted stateful Base without candidate design?',
        'diagnostic_code_ref': ref(__file__), 'data_refs': [ref(proposed)]})
    lease = ledger.claim(TRIAL, owner='trend-continuous', lease_seconds=1800)
    started = time.perf_counter()
    root = OUT/TRIAL/lease['token']
    root.mkdir(parents=True)
    try:
        version = state['versions'][state['active_version']]
        request = {'mandate': mandate, 'runtime': version['runtime'], 'lane': 'trend_following',
            'execution': mandate['execution'], 'constraints': mandate['constraints'],
            'window': {'start': '2020-08-13', 'end': '2026-09-08'}}
        provider = mandate['benchmarks']['deployed']
        prepared = prepare(provider, request, ROOT)
        store = RunStore(root)
        accounts, audits = {}, {}
        for name, cost, delay in [('normal', 1., 1), ('cost', 2., 1), ('delay', 1., 2)]:
            identity = account_request(request, provider, prepared, cost, delay)
            _, accounts[name] = execute_account(prepared['adapter'], store, store, canonical_hash(identity),
                identity, prepared['targets'], prepared['details'], cost=cost, delay=delay, withdrawal=False)
            table, _ = store.load_account(accounts[name]['account_id'], identity, required=True)
            audits[name] = prepared['adapter'].audit(table, prepared['targets'], cost)
            print(name+' fixed-provider audit passed.', flush=True)
        write_json(root/'accounts.json', accounts)
        write_json(root/'receipt.json', {'status': 'passed', 'audits': audits, 'mandate_ref': ref(proposed),
            'source_gate': mandate['data_admission_ref'], 'candidate_designs': 0, 'candidate_returns': 0})
        bundle = CentralStore().freeze_tree(root)
        ledger.finish(lease['token'], outcome={'finding': read_json(root/'receipt.json'), 'evidence_refs': [bundle]},
            usage={'seconds': time.perf_counter()-started, 'data_calls': 0,
                'storage_bytes': sum(p.stat().st_size for p in root.rglob('*') if p.is_file())},
            reflection={'observed': 'Three Base variants pass fixed evaluator preparation, account identity, persistence and independent audit.',
                'explanation': 'The actual stateful decision ledger is bound to the full source and session identity; empty planning frame explicitly means native stateful formation.',
                'next_action': 'Install the source-admitted mandate without changing criteria, statistics or cumulative budget, then preregister economic research.',
                'memory_application': 'All earlier artifacts, failures and exposed samples remain authoritative.',
                'failure_boundary': 'Engineering pass does not establish a new economic strategy or replacement eligibility.'})
        ledger.revise({'mandate': mandate,
            'reason': 'Completed data-before-design gate and stateful current Base admission; broaden only to source-verified, capital-admitted ETFs. No criteria, statistics, budget or history reset.',
            'authorization_ref': old_authorization(mandate)})
        write_json(OUT/'provider-admission-latest.json', {'receipt_ref': ref(root/'receipt.json'), 'bundle': bundle})
        print('Mandate v2 installed on the existing central trend ledger.', flush=True)
    except Exception as exc:
        write_json(root/'failure.json', {'type': type(exc).__name__, 'reason': str(exc)})
        CentralStore().freeze_tree(root)
        current = ledger.status()['state']
        if current['lease'] and current['lease']['token'] == lease['token']:
            ledger.fail(lease['token'], kind='implementation', reason=type(exc).__name__+': '+str(exc))
        raise


def old_authorization(mandate):
    return mandate['requirements_ref']


if __name__ == '__main__':
    main()
