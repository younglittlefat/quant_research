"""Append A200 target attribution and verify captured source/development bytes."""
from copy import deepcopy
import json
from pathlib import Path
import shutil

import pandas as pd

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import file_hash, write_json
from quant_research.continuity.central_ledger import MySQLResearchLedger

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'artifacts/aer-supplier-delivery-review-v1'
TRIAL = 'AER-SUPPLIER-DELIVERY-DEVELOPMENT-46'
REPORTS = ['aer-resume-exploration', 'aer-pmi-components-source', 'aer-pmi-delivery-source',
           'aer-pmi-vintage-failure', 'aer-pmi-release-vintages', 'aer-supplier-delivery-development']


def main():
    ledger = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT)
    before = ledger.status()['state']
    handoff = ledger.handoff(compact=True)
    assert not OUT.exists() and before['lease'] is None and not handoff['pending_trials']
    assert handoff['mode'] == 'broad_search' and handoff['new_trials'] == 46
    store = CentralStore()
    verified = []
    for name in REPORTS:
        report = json.loads((ROOT / 'reports' / (name + '.json')).read_text(encoding='utf-8'))
        bundle_ref = report['evidence_ref']
        manifest = json.loads(store.resolve(bundle_ref['sha256']).read_text(encoding='utf-8'))
        count = size = 0
        for member, item in manifest['files'].items():
            path = store.resolve(item['sha256'])
            assert path.stat().st_size == item['byte_size']
            local = Path(bundle_ref['path']).parent / member
            assert file_hash(local) == item['sha256'], str(local)
            count += 1; size += item['byte_size']
        verified.append({'report': name, 'bundle_ref': bundle_ref, 'members': count,
                         'bytes': size, 'nas_and_local_hashes_match': True})

    # The changed Git projection must not remove access to its earlier authorization bytes.
    resume = json.loads((ROOT / 'reports/aer-resume-exploration.json').read_text(encoding='utf-8'))
    old_auth = resume['audit']['authority']
    assert file_hash(store.resolve(old_auth['sha256'])) == old_auth['sha256']
    result = json.loads((ROOT / 'reports/aer-supplier-delivery-development.json').read_text(encoding='utf-8'))
    source = Path(result['evidence_ref']['path']).parent
    receipt = pd.read_parquet(source / 'receipt-information.parquet').set_index('formation_date')
    base = pd.read_parquet(source / 'targets-deployed.parquet').set_index('trade_date')
    assert receipt.index.equals(base.index)
    domestic = ['159915.SZ', '510050.SH', '510300.SH', '510500.SH', '510880.SH',
                '512000.SH', '512100.SH', '512880.SH', '515000.SH']
    i = receipt.information.eq(True); raw = receipt.raw_delivery.eq(True)
    d = base[domestic].sum(axis=1) > 1e-12
    rebalance = receipt.rebalance.eq(True)
    attribution = {
        'scope': 'Post-result attribution of frozen targets only; no new strategy or account.',
        'development_days': len(base), 'start': str(base.index.min().date()),
        'end': str(base.index.max().date()),
        'base_bond_nonzero_days': int((base['511260.SH'] > 1e-12).sum()),
        'base_bond_mean_target': float(base['511260.SH'].mean()),
        'base_domestic_nonzero_days': int(d.sum()),
        'fallback_days': int(receipt.warmup_base_fallback.sum()),
        'eligible_rebalances': int(rebalance.sum()),
        'consumed_release_months': int(receipt.loc[rebalance, 'release_month'].nunique()),
        'information_rebalance_sign_changes': int(receipt.loc[rebalance, 'information'].astype(int).diff().abs().sum()),
        'information_true_days': int(i.sum()), 'raw_true_days': int(raw.sum()),
        'information_true_domestic_days': int((i & d).sum()),
        'raw_true_domestic_days': int((raw & d).sum()),
        'signal_disagree_days': int((i != raw).sum()),
        'signal_disagree_domestic_days': int(((i != raw) & d).sum()),
        'target_activity': result['result']['target_activity'],
        'native_accounts': 0, 'development_returns': None, 'power': None,
        'candidate_full_return': None, 'deployment_qualified': False,
        'source_refs': [{'path': str(source / n), 'sha256': file_hash(source / n)} for n in
                        ['receipt-information.parquet', 'targets-deployed.parquet', 'target-activity.json']]}
    assert result['result']['development_accounts'] == 0 and not result['development_metrics']
    assert result['result']['stop_stage'] == 'target_activity'
    OUT.mkdir()
    write_json(OUT / 'target-attribution.json', attribution)
    write_json(OUT / 'source-readback.json', {'bundles': verified, 'old_authorization_ref': old_auth,
                                           'old_authorization_resolved': True})
    projection = ['AGENTS.md', 'docs/agent-handoff.md', 'docs/development-plan.md',
                  'docs/adaptive-etf-data-ready-continuation.md',
                  'docs/adaptive-etf-supplier-delivery-development.md',
                  'reports/aer-data-ready-research-review.md', 'reports/aer-qualification-pause.md',
                  'reports/aer-supplier-delivery-review.md',
                  'tests/test_aer_pmi_vintages.py', 'tests/test_aer_supplier_delivery.py',
                  'tools/aer_resume_exploration.py', 'tools/aer_pmi_components_source.py',
                  'tools/aer_pmi_delivery_source.py', 'tools/aer_pmi_release_vintages.py',
                  'tools/aer_supplier_delivery_provider.py', 'tools/aer_supplier_delivery_development.py',
                  'tools/aer_supplier_delivery_review.py']
    projection += ['reports/' + name + '.json' for name in REPORTS]
    for name in projection:
        dest = OUT / 'projection' / name
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(ROOT / name, dest)
    bundle = store.freeze_tree(OUT)
    manifest = json.loads(store.resolve(bundle['sha256']).read_text(encoding='utf-8'))
    for item in manifest['files'].values():
        store.resolve(item['sha256'])
    reflection = deepcopy(before['trials'][TRIAL]['reflection'])
    reflection.update({
        'trial_id': TRIAL,
        'observed': 'Target activity failed: four interventions versus Base, two versus raw delivery; no native accounts or returns.',
        'explanation': 'The predefined domestic equity sleeve was nonzero on146/609 days; Base held511260 on463 days. Signals disagreed on157 days but only55 overlapped domestic exposure. Monthly information produced insufficient independent target interventions under the frozen rule. This is not a return loss or computed power failure.',
        'next_action': 'Continue broad search using exact legacy definitions and verified source bytes. Do not retune A200 or run its full accounts. Register any needed source allocation in the same ledger before execution.',
        'asset_attribution': {'ref': {'path': str(OUT / 'target-attribution.json'),
                                    'sha256': file_hash(OUT / 'target-attribution.json')},
                              'scope': 'Target holdings only; asset PnL was not computed.'},
        'regime_attribution': 'No account regime returns. Frozen target signal/exposure overlap is in the added evidence.',
        'bad_windows': 'Not computed because no native account was admitted.',
        'failure_boundary': 'Insufficient target intervention sample for this exact candidate and control. No full negative return conclusion, no global rejection of supply-friction mechanisms, no independently identified supply shock, no complete-history novelty claim.',
        'learning_refs': [bundle]})
    ledger.reflect(reflection)
    after = ledger.status()['state']
    for key in ['used', 'exposures', 'confirmations', 'rounds', 'versions', 'active_version']:
        assert before[key] == after[key], key
    for key, trial in before['trials'].items():
        remove = {'reflection', 'reflections'} if key == TRIAL else set()
        assert {k: v for k, v in trial.items() if k not in remove} == {
            k: v for k, v in after['trials'][key].items() if k not in remove}, key
    summary = {'evidence_ref': bundle, 'target_attribution': attribution,
               'source_readback': verified, 'new_projection_members_verified': len(manifest['files']),
               'state_preservation_checked': True, 'handoff': ledger.handoff(compact=True)}
    destination = ROOT / 'reports/aer-supplier-delivery-review.json'
    write_json(destination, summary)
    obj = store.stage_object(destination); store.register_objects([obj]); store.resolve(obj['sha256'])
    print(json.dumps({'report': str(destination), 'evidence_ref': bundle,
                      'verified_source_members': sum(v['members'] for v in verified),
                      'projection_members': len(manifest['files']),
                      'handoff': summary['handoff']}, ensure_ascii=False))


if __name__ == '__main__':
    main()
