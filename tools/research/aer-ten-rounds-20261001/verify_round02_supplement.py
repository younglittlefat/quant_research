"""Read-only native verification for AER236's six supplementary reference accounts."""
from datetime import datetime, timezone
from pathlib import Path
import sys

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import RunStore, file_hash, read_json, write_json
from quant_research.continuity.implementation import inspect_participation
from quant_research.continuity.session import reference
from quant_research.core.evaluation import metrics, paired_metrics

ROOT = Path(__file__).resolve().parents[3]
RUN = 'research-f639779ade4b4ff2b87f42f33ff0b9b3'
CHILD = Path('D:/git/quant-research-aer-ten-20261001-02')
ART = CHILD / 'artifacts/research-sessions' / RUN
REPORT = ROOT / 'reports/aer-ten-rounds-20261001/receipts/round-02'
sys.path.insert(0, str(ROOT / 'tools'))
from aer_development_evaluation import financial_review


def test_round02_supplement_native_accounts():
    receipt_path = REPORT / 'supplement-native-check.json'
    assert not receipt_path.exists()
    central = CentralStore()
    body, revision = central.get('research_session', 'adaptive_etf_rotation/' + RUN)
    assert body['status'] == 'completed' and len(body['comparisons']) == 5
    frozen_path = ART / 'strong-controls/freeze/inventory.json'
    frozen_ref = reference(frozen_path)
    assert file_hash(central.resolve(frozen_ref['sha256'])) == frozen_ref['sha256']
    inventory = read_json(frozen_path)['items']
    checked, rows, new_ids = [frozen_ref], [], set()
    for item in ('AER236-01', 'AER236-02'):
        frozen = inventory[item]
        assert frozen['post_outcome'] and not frozen['N_M_R_credit']
        assert frozen['registered_comparison'] is False
        out = ART / 'strong-controls' / item / 'native-evaluation'
        result_ref = reference(out / 'result.json')
        result = read_json(central.resolve(result_ref['sha256']))
        checked.append(result_ref)
        assert result['original_trial'] == frozen['original_trial']
        assert result['cohort_sessions'] == 609 and result['initial_cash'] == 50000
        assert result['accounts_computed'] == 3 and result['original_accounts_reused'] == 6
        delivery = [r for r in body['deliveries'] if r['item_id'] == item + '-static-strong-reference']
        assert len(delivery) == 1 and delivery[0]['status'] == 'completed'
        assert delivery[0]['result_ref'] == result_ref
        assert not any(k in delivery[0] for k in ('trial_id', 'comparison_id', 'economic_review_ref'))
        bundle = read_json(ART / 'strong-controls' / item / 'bundle-ref.json')
        restored = central.restore_tree(bundle['sha256'], ROOT / 'artifacts/aer-ten-rounds-20261001'
                                        / 'round-02-supplement-readback' / bundle['sha256'][:16])
        restored_root = Path(restored['path'])
        assert file_hash(restored_root / 'result.json') == result_ref['sha256']
        tables, identities = {}, {}
        roles = result['account_manifest_refs']
        assert set(roles) == set(frozen['accounts']) and len(roles) == 9
        for role, manifest_ref in roles.items():
            manifest_path = Path(manifest_ref['path'])
            assert file_hash(manifest_path) == manifest_ref['sha256']
            manifest = read_json(central.resolve(manifest_ref['sha256']))
            account_id, identity = manifest_path.parent.name, manifest['identity']
            assert account_id == frozen['accounts'][role]['account_id']
            assert identity['initial_cash'] == 50000
            if role.startswith('matched:'):
                assert identity == frozen['accounts'][role]['identity']
                new_ids.add(account_id)
                native_root = restored_root / 'run'
                assert file_hash(native_root / 'accounts' / account_id / 'manifest.json') == manifest_ref['sha256']
            else:
                assert manifest_ref == frozen['accounts'][role]['manifest_ref']
                native_root = manifest_path.parents[2]
            tables[role], loaded = RunStore(native_root).load_account(account_id, identity, required=True)
            assert loaded['audit']['status'] == 'passed'
            assert len(tables[role]['daily_equity']) == 609
            identities[role] = identity
            if identity.get('implementation_check'):
                participation = inspect_participation(tables[role], identity['implementation_check'], identity['delay'])
                assert participation['status'] == 'passed'
                assert loaded['audit']['implementation'] == participation
            checked.append(manifest_ref)
            checked.extend({'path': str(manifest_path.parent / table['file']), 'sha256': table['sha256']}
                           for table in manifest['tables'].values())
            actual_metrics = metrics(tables[role]['daily_equity'].daily_return.to_numpy())
            assert actual_metrics == result['metrics'][role]
        for variant in ('normal', 'cost', 'delay'):
            candidate = 'information:' + variant
            for control in ('deployed', 'matched'):
                other = control + ':' + variant
                for field in ('sources', 'engine', 'initial_cash', 'cost', 'delay', 'withdrawal',
                              'execution_session', 'execution_units', 'slot_limit', 'account_window'):
                    assert identities[candidate].get(field) == identities[other].get(field)
                assert (paired_metrics(tables[candidate]['daily_equity'], tables[other]['daily_equity'])
                        == result['comparisons'][other])
        actual = financial_review(tables, 'matched', initial_cash=50000,
                                  scenarios=('normal', 'cost', 'delay'), identities=identities)
        assert actual == result['financial_review']
        rows.append({'item': item, 'result_ref': result_ref, 'bundle': bundle, 'readback': restored,
                     'native_summary_roles': len(actual['account_summary']['roles']),
                     'new_reference_accounts': 3, 'old_account_references': 6,
                     'static_code': result['static_code'],
                     'candidate_gap_pp': {v: 100 * result['comparisons']['matched:' + v]['annual_return_gap']
                                          for v in ('normal', 'cost', 'delay')}})
    central.resolve_many(r['sha256'] for r in checked)
    assert len(new_ids) == 6
    receipt = {'status': 'passed', 'run_id': RUN, 'session_revision': revision,
               'checked_at': datetime.now(timezone.utc).isoformat(), 'appendices': rows,
               'new_reference_accounts': 6, 'old_account_references': 12,
               'N_M_R_credit': False, 'registered_comparisons': 5,
               'native_summary_roles': 18, 'NAS_readback': True, 'checked_refs': checked,
               'scope': ('Original manifests and restored supplementary native tables; metrics, dual-period summaries, '
                         'account conditions and implementation rechecked without replaying trades.')}
    write_json(receipt_path, receipt)
    central.archive_evidence([reference(receipt_path)], ROOT)
