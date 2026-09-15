"""Verify frozen source/account bytes and append A201 financial interpretation."""
from copy import deepcopy
import json
from pathlib import Path
import shutil

import pandas as pd

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json, write_json, file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.core.evaluation import metrics
from quant_research.core.experiment import canonical_hash

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'artifacts/aer-credit-investment-review-v1'
INPUT = ROOT / 'artifacts/aer-credit-investment-development-v1'
TRIAL = 'AER-CREDIT-INVESTMENT-DEVELOPMENT-49'


def ref(path):
    return {'path': str(path), 'sha256': file_hash(path)}


def main():
    ledger = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT)
    before = ledger.status()['state']; handoff = ledger.handoff(compact=True)
    assert before['lease'] is None and not handoff['pending_trials'] and handoff['new_trials'] == 49
    assert not OUT.exists()
    store = CentralStore(); verified = []
    names = ['aer-credit-composition-source-v1', 'aer-credit-common-source-v1',
             'aer-credit-investment-development-v1', 'aer-credit-source-gap-review-v1',
             'aer-history-v14', 'aer-history-v15']
    manifests = {}
    for name in names:
        path = ROOT / 'artifacts' / name / 'artifact_bundle.json'
        bundle_ref = ref(path)
        manifest = read_json(store.resolve(bundle_ref['sha256'])); manifests[name] = manifest
        size = 0
        for member, item in manifest['files'].items():
            nas = store.resolve(item['sha256'])
            assert nas.stat().st_size == item['byte_size']
            assert file_hash(path.parent / member) == item['sha256'], name + '/' + member
            size += item['byte_size']
        verified.append({'bundle': name, 'ref': bundle_ref, 'members': len(manifest['files']),
                         'bytes': size, 'nas_and_local_hashes_match': True})

    result = read_json(ROOT / 'reports/aer-credit-investment-development.json')
    accounts = read_json(INPUT / 'accounts.json'); audit = read_json(INPUT / 'native-audits.json')
    review = read_json(INPUT / 'development-review.json')
    assert len(accounts) == 6 and result['result']['development_accounts'] == 6
    member_map = manifests['aer-credit-investment-development-v1']['files']
    restored = {}; validations = []
    for role, account in accounts.items():
        account_id = account['account_id']; prefix = 'run/accounts/' + account_id + '/'
        manifest_ref = member_map[prefix + 'manifest.json']
        assert manifest_ref['sha256'] == account['manifest_sha256']
        manifest = read_json(store.resolve(manifest_ref['sha256']))
        assert manifest['identity'] == account['identity'] and canonical_hash(manifest['identity']) == account_id
        assert len(manifest['tables']) == 7 and audit[role]['status'] == 'passed'
        tables = {}
        for table, info in manifest['tables'].items():
            assert info['sha256'] == member_map[prefix + info['file']]['sha256']
            frame = pd.read_parquet(store.resolve(info['sha256']))
            assert len(frame) == info['rows'] and frame.columns.tolist() == info['columns']
            tables[table] = frame
        daily = tables['daily_equity'].set_index('trade_date')
        marks = tables['holding_ledger'].groupby('trade_date').market_value_cny.sum().reindex(daily.index, fill_value=0.)
        accounting_error = float((marks + daily.cash_cny + daily.receivable_cny - daily.nav_cny).abs().max())
        assert accounting_error < 1e-7
        observed = metrics(daily.daily_return.to_numpy())
        metric_error = max(abs(float(v) - float(result['development_metrics'][role][k])) for k, v in observed.items())
        assert metric_error < 1e-12
        wealth_error = abs(50000. * float((1. + daily.daily_return).prod()) - float(daily.nav_cny.iloc[-1]))
        assert wealth_error < 1e-7
        restored[role] = tables
        validations.append({'role': role, 'account_id': account_id, 'nas_tables_read': 7,
            'identity_verified': True, 'metric_max_difference': metric_error,
            'accounting_max_error_cny': accounting_error, 'compounded_nav_error_cny': wealth_error,
            'native_audit_status': audit[role]['status'],
            'opening_tradability_certified': audit[role]['capacity']['opening_tradability_certified']})

    old = ROOT / 'artifacts/aer-ready-base-v3'
    old_refs = read_json(old / 'accounts.json'); parity = []
    for variant in ['normal', 'cost']:
        old_id = old_refs['2021-07-01_2023-12-29:' + variant]['account_id']
        prior = pd.read_parquet(old / 'run/accounts' / old_id / 'daily_equity.parquet')
        current = restored['deployed:' + variant]['daily_equity']
        current_id = accounts['deployed:' + variant]['account_id']
        assert prior.item_id.unique().tolist() == [old_id]
        assert current.item_id.unique().tolist() == [current_id]
        pd.testing.assert_frame_equal(prior.drop(columns='item_id'),
                                      current.drop(columns='item_id'), check_exact=True)
        parity.append({'variant': variant, 'old_account_id': old_id,
                       'current_account_id': current_id,
                       'excluded_identifier_column': 'item_id', 'own_account_identifiers_verified': True,
                       'daily_value_columns_equal': True,
                       'compared_columns': current.drop(columns='item_id').columns.tolist(),
                       'previous_daily_ref': ref(old / 'run/accounts' / old_id / 'daily_equity.parquet')})
    contrasts = {}
    for variant in ['normal', 'cost']:
        a = review['roles']['information:' + variant]
        for comparator in ['deployed', 'fixed_mix']:
            b = review['roles'][comparator + ':' + variant]
            contrasts[comparator + ':' + variant] = {
                'net_pnl_difference_cny': sum(a['asset_pnl_cny'].values()) - sum(b['asset_pnl_cny'].values()),
                'commission_saving_cny': b['fees_cny'] - a['fees_cny'],
                'asset_pnl_difference_cny': {code: a['asset_pnl_cny'].get(code, 0.) - b['asset_pnl_cny'].get(code, 0.)
                    for code in sorted(set(a['asset_pnl_cny']) | set(b['asset_pnl_cny']))},
                'scope': 'Frozen account path attribution; commission savings do not represent a fee-free replay.'}
    financial = {'contrasts': contrasts, 'native_accounts': validations, 'base_parity': parity,
                 'first_parity_check': {'status': 'failed_identifier_comparison',
                     'reason': 'Initial full-table equality compared distinct account item_id values. Both labels match their own account; every other daily column is exactly equal.',
                     'research_replayed': False, 'account_values_modified': False,
                     'ledger_mutated_before_failure': False},
                 'source_readback': verified, 'old_and_new_results_preserved': True,
                 'full_candidate_return': None, 'deployment_qualified': False}
    OUT.mkdir(); write_json(OUT / 'financial-readback.json', financial)
    projection = ['AGENTS.md', 'docs/agent-handoff.md', 'docs/development-plan.md',
        'docs/adaptive-etf-data-ready-continuation.md', 'docs/adaptive-etf-credit-investment-development.md',
        'reports/aer-data-ready-research-review.md', 'reports/aer-credit-investment-review.md',
        'reports/aer-credit-composition-source.json', 'reports/aer-credit-common-source.json',
        'reports/aer-credit-investment-development.json', 'tests/test_aer_credit_composition.py',
        'tests/test_aer_credit_investment.py', 'tools/aer_credit_composition_source.py',
        'tools/aer_credit_common_source.py', 'tools/aer_credit_investment_provider.py',
        'tools/aer_credit_investment_development.py', 'tools/aer_credit_investment_review.py']
    for name in projection:
        dest = OUT / 'projection' / name; dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(ROOT / name, dest)
    bundle = store.freeze_tree(OUT)
    new_manifest = read_json(store.resolve(bundle['sha256']))
    for item in new_manifest['files'].values(): store.resolve(item['sha256'])
    reflection = deepcopy(before['trials'][TRIAL]['reflection'])
    reflection.update({'trial_id': TRIAL,
        'observed': 'Six native development accounts completed. Normal annual return information-1.647%,Base+0.624%,fixed mix-0.963%; all four original power/MDE tests failed.',
        'explanation': 'Information allocated more actual average510300 weight and less511260 weight than Base/fixed mix. Larger equity loss and smaller bond contribution explain most underperformance despite lower commissions. Partial2021 improved,2022/2023 worsened. Normal control power75.86% still fails80% and Base/stress contrasts also fail.',
        'next_action': 'Preserve A201 without changing its fraction, smoothing or sign; continue exact-history and data-first exploration of a materially different mechanism.',
        'asset_attribution': {'ref': ref(OUT / 'financial-readback.json'), 'scope': 'Six native account tables read from NAS; asset net PnL differences and commission savings on original executed paths.'},
        'regime_attribution': {'ref': ref(INPUT / 'development-review.json'), 'interpretation': 'Less loss in partial2021; worse than both controls in2022 and2023; no independent regime confirmation.'},
        'bad_windows': {'ref': ref(INPUT / 'development-review.json'), 'scope': 'Worst20-day sums of daily active returns in exposed development, not separate compound return tests.'},
        'concentration': {'ref': ref(INPUT / 'development-review.json'), 'interpretation': 'Normal mean510300 weights22.98%/16.98%/21.54%,511260 weights40.25%/66.89%/54.60% for information/Base/fixed mix.'},
        'information_clock': 'Source48 six common release-based flow changes, including possible cumulative revisions; every source dependency available by formation. Original capture timing and opening depth remain unqualified.',
        'control_findings': {'ref': ref(INPUT / 'result.json'), 'interpretation': 'Target/actual intervention tests passed; all four original power/MDE gates failed, including the75.86% ordinary-cost control comparison.'},
        'failure_boundary': 'Inconclusive development with observed negative return differences; no full-period candidate negative conclusion or global rejection of loan-maturity information. No retuning based on closeness to power threshold.',
        'learning_refs': [bundle]})
    ledger.reflect(reflection)
    after = ledger.status()['state']
    for key in ['used', 'exposures', 'confirmations', 'rounds', 'versions', 'active_version']:
        assert before[key] == after[key], key
    for key, trial in before['trials'].items():
        exclude = {'reflection', 'reflections'} if key == TRIAL else set()
        assert {k: v for k, v in trial.items() if k not in exclude} == {
            k: v for k, v in after['trials'][key].items() if k not in exclude}, key
    summary = {'evidence_ref': bundle, 'financial_readback': financial,
               'projection_members_verified': len(new_manifest['files']),
               'state_preservation_checked': True, 'handoff': ledger.handoff(compact=True)}
    path = ROOT / 'reports/aer-credit-investment-review.json'; write_json(path, summary)
    obj = store.stage_object(path); store.register_objects([obj]); store.resolve(obj['sha256'])
    print(json.dumps({'evidence_ref': bundle, 'source_members_verified': sum(v['members'] for v in verified),
        'native_accounts_verified': len(validations), 'native_tables_verified': sum(v['nas_tables_read'] for v in validations),
        'base_daily_value_parity': parity, 'handoff': summary['handoff']}, ensure_ascii=False))


if __name__ == '__main__':
    main()
