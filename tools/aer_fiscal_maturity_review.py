"""Read back A202 books and append the missing-control implementation correction."""
from copy import deepcopy
import json
from pathlib import Path
import shutil

import numpy as np
import pandas as pd

from aer_development_evaluation import required_sleeve_feasibility, required_sleeve_participation, ref
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json, write_json, file_hash, Snapshot
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.core.evaluation import metrics
from quant_research.core.experiment import canonical_hash

ROOT = Path(__file__).resolve().parents[1]
INPUT = ROOT / 'artifacts/aer-fiscal-maturity-development-v1'
OUT = ROOT / 'artifacts/aer-fiscal-maturity-review-v1'
TRIAL = 'AER-FISCAL-MATURITY-DEVELOPMENT-51'


def main():
    ledger = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT)
    before = ledger.status()['state']; handoff = ledger.handoff(compact=True)
    assert before['lease'] is None and not handoff['pending_trials'] and handoff['new_trials'] == 51
    assert not OUT.exists()
    store = CentralStore(); verified = []; manifests = {}
    for name in ['aer-deposit-composition-source-v1', 'aer-fiscal-maturity-development-v1', 'aer-history-v16', 'aer-history-v17']:
        path = ROOT / 'artifacts' / name / 'artifact_bundle.json'; manifest = read_json(store.resolve(file_hash(path)))
        manifests[name] = manifest
        for member, obj in manifest['files'].items():
            nas = store.resolve(obj['sha256']); assert nas.stat().st_size == obj['byte_size']
            assert file_hash(path.parent / member) == obj['sha256'], name + '/' + member
        verified.append({'bundle': name, 'ref': ref(path), 'members': len(manifest['files']), 'nas_and_local_hashes_match': True})
    result = read_json(ROOT / 'reports/aer-fiscal-maturity-development.json')
    design = read_json(INPUT / 'design.json'); accounts = read_json(INPUT / 'accounts.json')
    audits = read_json(INPUT / 'native-audits.json'); review = read_json(INPUT / 'development-review.json')
    old_helper = next(r for r in design['plan']['data_refs'] if Path(r['path']).name == 'aer_development_evaluation.py')
    old_helper_path = store.resolve(old_helper['sha256'])
    assert old_helper['sha256'] != file_hash(ROOT / 'tools/aer_development_evaluation.py')
    assert 'required_instruments' not in design['plan'], 'Original missing declaration must not be rewritten'
    config = design['providers']['deployed']['config']; snapshot = Snapshot(Path(config['snapshot_root']))
    assert snapshot.identity == config['snapshot_identity']
    q = snapshot.table('etf_quotes'); q = q.loc[q.ts_code.eq('511010.SH')].set_index('trade_date')
    q.index = pd.to_datetime(q.index)
    marks = q[['raw_close']].rename(columns={'raw_close': '511010.SH'})
    member_map = manifests['aer-fiscal-maturity-development-v1']['files']
    restored = {}; validations = []; implementation = {}; feasibility = {}; lot_paths = []; lots = {}
    for role, account in accounts.items():
        account_id = account['account_id']; prefix = 'run/accounts/' + account_id + '/'
        obj = member_map[prefix + 'manifest.json']; assert obj['sha256'] == account['manifest_sha256']
        manifest = read_json(store.resolve(obj['sha256']))
        assert manifest['identity'] == account['identity'] and canonical_hash(manifest['identity']) == account_id
        assert len(manifest['tables']) == 7 and audits[role]['status'] == 'passed'
        tables = {}
        for table, spec in manifest['tables'].items():
            assert spec['sha256'] == member_map[prefix + spec['file']]['sha256']
            frame = pd.read_parquet(store.resolve(spec['sha256']))
            assert len(frame) == spec['rows'] and frame.columns.tolist() == spec['columns']; tables[table] = frame
        daily = tables['daily_equity'].set_index('trade_date')
        held = tables['holding_ledger'].groupby('trade_date').market_value_cny.sum().reindex(daily.index, fill_value=0.)
        accounting_error = float((held + daily.cash_cny + daily.receivable_cny - daily.nav_cny).abs().max())
        assert accounting_error < 1e-7
        observed = metrics(daily.daily_return.to_numpy())
        metric_error = max(abs(float(v) - float(result['development_metrics'][role][k])) for k, v in observed.items())
        assert metric_error < 1e-12
        wealth_error = abs(50000. * float((1. + daily.daily_return).prod()) - float(daily.nav_cny.iloc[-1])); assert wealth_error < 1e-7
        validations.append({'role': role, 'account_id': account_id, 'nas_tables_read': 7,
            'identity_verified': True, 'metric_max_difference': metric_error, 'accounting_max_error_cny': accounting_error,
            'compounded_nav_error_cny': wealth_error, 'native_audit_status': audits[role]['status'],
            'opening_tradability_certified': audits[role]['capacity']['opening_tradability_certified']})
        restored[role] = tables
        if role.startswith('deployed:'): continue
        targets = tables['frozen_targets'].set_index('formation_date')
        implementation[role] = required_sleeve_participation(targets, tables, ['511010.SH'])
        feasibility[role] = required_sleeve_feasibility(targets, marks, 50000., ['511010.SH'])
        applied = targets['511010.SH'].shift(1).reindex(daily.index).fillna(0.)
        allocation = daily.open_nav_cny * applied; minimum = 100. * q.raw_open.reindex(daily.index)
        ratio = allocation / minimum; positive = applied.gt(0)
        desired = np.floor(ratio) * 100
        assert np.isfinite(ratio[positive]).all()
        path = pd.DataFrame({'trade_date': daily.index, 'role': role, 'lagged_target_weight': applied,
            'original_open_nav_cny': daily.open_nav_cny, 'original_open_price': minimum / 100.,
            'target_allocation_cny': allocation, 'one_lot_market_value_cny': minimum,
            'one_lot_fraction': ratio, 'desired_shares_before_cash_fees_or_tradability': desired})
        lot_paths.append(path.reset_index(drop=True))
        lots[role] = {'positive_target_execution_days': int(positive.sum()), 'days_can_form_one_lot': int(ratio[positive].ge(1.).sum()),
            'max_one_lot_fraction': float(ratio[positive].max()), 'average_cash_weight': float(daily.cash_weight.mean()),
            'mean_short_weight': float(tables['holding_ledger'].loc[lambda x: x.ts_code.eq('511010.SH'), 'weight'].sum() / len(daily)),
            'reconstruction_scope': 'Original next-session target, original opening NAV and frozen raw open; reproduces desired 100-share floor before fees. No new account or capital scenario.'}
        if role.startswith('fixed_duration:'):
            assert (desired[positive] == 0).all() and not implementation[role]['passed'] and not feasibility[role]['passed']
        else:
            assert implementation[role]['passed'] and feasibility[role]['passed']
    assert len(restored) == 6
    old = ROOT / 'artifacts/aer-ready-base-v3'; prior_refs = read_json(old / 'accounts.json')
    prior_manifest = read_json(store.resolve(file_hash(old / 'artifact_bundle.json'))); parity = []
    for variant in ['normal', 'cost']:
        old_id = prior_refs['2021-07-01_2023-12-29:' + variant]['account_id']
        old_obj = prior_manifest['files']['run/accounts/' + old_id + '/daily_equity.parquet']
        prior = pd.read_parquet(store.resolve(old_obj['sha256'])); current = restored['deployed:' + variant]['daily_equity']
        current_id = accounts['deployed:' + variant]['account_id']
        assert prior.item_id.unique().tolist() == [old_id] and current.item_id.unique().tolist() == [current_id]
        pd.testing.assert_frame_equal(prior.drop(columns='item_id'), current.drop(columns='item_id'), check_exact=True)
        parity.append({'variant': variant, 'old_account_id': old_id, 'current_account_id': current_id,
                       'only_excluded_identifier': 'item_id', 'all_other_daily_columns_exactly_equal': True})
    financial = {'qualification_correction': {'status': 'blocked_qualification',
        'reason': 'Both fixed-duration control accounts never buy or hold required511010. First-positive target also fails original capital rule. Original power/return outputs describe unmatched implemented paths.',
        'original_status_preserved': result['result']['status'], 'original_power_checks_passed': sum(g['passed'] for g in result['result']['gates'].values()),
        'required_exposure_declaration_absent_in_original_plan': True, 'accounts_replayed': False, 'old_result_rewritten': False},
        'source_readback': verified, 'native_account_validation': validations, 'base_parity': parity,
        'required_sleeve_feasibility': feasibility, 'required_sleeve_participation': implementation,
        'lot_floor_diagnosis': lots, 'old_evaluator_ref': old_helper,
        'new_evaluator_ref': ref(ROOT / 'tools/aer_development_evaluation.py'),
        'full_candidate_return': None, 'deployment_qualified': False}
    OUT.mkdir(); write_json(OUT / 'financial-readback.json', financial)
    pd.concat(lot_paths, ignore_index=True).to_parquet(OUT / 'original-lot-floor-paths.parquet', index=False)
    shutil.copy2(old_helper_path, OUT / 'original-development-evaluator.py')
    shutil.copy2(ROOT / 'artifacts/aer-fiscal-temp-cleanup.json', OUT / 'temporary-transfer.json')
    projection = ['AGENTS.md', 'docs/agent-handoff.md', 'docs/development-plan.md', 'docs/framework-hardening.md',
        'docs/adaptive-etf-fiscal-maturity-development.md', 'reports/aer-data-ready-research-review.md',
        'reports/aer-deposit-composition-source.json', 'reports/aer-fiscal-maturity-development.json', 'reports/aer-fiscal-maturity-review.md',
        'tests/test_aer_deposit_composition.py', 'tests/test_aer_fiscal_maturity.py', 'tests/test_aer_development_gate.py',
        'tests/test_aer_required_sleeve.py', 'tools/aer_development_evaluation.py', 'tools/aer_deposit_composition_source.py',
        'tools/aer_fiscal_maturity_provider.py', 'tools/aer_fiscal_maturity_development.py', 'tools/aer_fiscal_maturity_review.py']
    for name in projection:
        dest = OUT / 'projection' / name; dest.parent.mkdir(parents=True, exist_ok=True); shutil.copy2(ROOT / name, dest)
    bundle = store.freeze_tree(OUT); frozen = read_json(store.resolve(bundle['sha256']))
    for obj in frozen['files'].values(): store.resolve(obj['sha256'])
    reflection = deepcopy(before['trials'][TRIAL]['reflection'])
    reflection.update({'trial_id': TRIAL,
        'observed': 'Six development accounts archived; original power3/4passed but both fixed-duration controls have zero511010 buy fills and holdings. Normal returns information-0.045%,Base+0.624%,control+0.271%.',
        'explanation': 'Control first-positive511010 allocation11260.64CNY is below one-lot close value12534.90 before fees. All406 positive-target execution days round to zero desired shares. Control becomes cash, not the intended shorter-maturity holding; original power cannot qualify this mechanism comparison.',
        'eligibility_correction': financial['qualification_correction'],
        'asset_attribution': {'ref': ref(INPUT / 'development-review.json'), 'interpretation': 'Normal short511010 net PnL-294CNY and long511260+2163 versus Base long+2650; fees already included in net asset PnL.'},
        'regime_attribution': {'ref': ref(INPUT / 'development-review.json'), 'interpretation': '2023 information10.78% trailsBase12.22% andcontrol11.32%; partial-year differences are descriptive and the control is unimplemented.'},
        'bad_windows': {'ref': ref(INPUT / 'development-review.json'), 'scope': 'Exposed development20-day sums only; not independent compound-return tests.'},
        'concentration': {'ref': ref(OUT / 'financial-readback.json'), 'interpretation': 'Normal information/control short weights8.51%/0%,cash22.01%/29.50%; shared forecast risk does not imply matched implemented exposure.'},
        'control_findings': {'ref': ref(OUT / 'financial-readback.json'), 'interpretation': 'Required short maturity missing in both control costs. New first-positive capital and native participation checks detect it before candidate statistics in future plans.'},
        'information_clock': 'Original dated deposit changes available by formation; cumulative revisions possible. Fiscal deposits are not identical to PBOC government cash/reserves; no causal shock or historical opening-depth certification.',
        'failure_boundary': 'Inconclusive and execution-control qualification blocked for this exact definition. Old results retained; not a completed negative fiscal-duration strategy or permission to resize capital/sleeve, flip sign or change carriers.',
        'next_action': 'Keep A202 frozen. Before a materially different data-ready hypothesis, explicitly declare required instruments and verify first-positive lot feasibility plus actual participation. No full A202 replay or threshold relaxation.',
        'learning_refs': [bundle]})
    ledger.reflect(reflection); after = ledger.status()['state']
    for key in ['used', 'exposures', 'confirmations', 'rounds', 'versions', 'active_version']: assert before[key] == after[key], key
    for key, trial in before['trials'].items():
        excluded = {'reflection', 'reflections'} if key == TRIAL else set()
        assert {k: v for k, v in trial.items() if k not in excluded} == {k: v for k, v in after['trials'][key].items() if k not in excluded}, key
    summary = {'evidence_ref': bundle, 'financial_readback': financial, 'projection_members_verified': len(frozen['files']),
        'state_preservation_checked': True, 'temporary_transfer': {'path': 'D:/quant-research-temp-20260911/a202-verification',
            'status': 'awaiting_manual_delete', 'files_verified': 116, 'links_preserved_without_traversal': 4,
            'deletion_rejected_by_automatic_approval': True}, 'handoff': ledger.handoff(compact=True)}
    path = ROOT / 'reports/aer-fiscal-maturity-review.json'; write_json(path, summary)
    obj = store.stage_object(path); store.register_objects([obj]); store.resolve(obj['sha256'])
    print(json.dumps({'evidence_ref': bundle, 'source_members_verified': sum(x['members'] for x in verified),
        'native_accounts_verified': len(validations), 'native_tables_verified': sum(x['nas_tables_read'] for x in validations),
        'qualification_correction': financial['qualification_correction'], 'handoff': summary['handoff']}, ensure_ascii=False))


if __name__ == '__main__':
    main()
