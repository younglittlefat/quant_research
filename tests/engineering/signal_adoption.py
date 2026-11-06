"""Frozen signal-adoption evidence. No research task or account replay is run."""
from __future__ import annotations

import argparse
import builtins
from dataclasses import asdict
from datetime import datetime, timezone
import json
from pathlib import Path
import sys
import traceback
import time

import pandas as pd

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import file_hash
from quant_research.continuity.contracts import environment_identity, runtime_identity
from quant_research.core.experiment import canonical_hash
from quant_research.runner import frame_identity
from quant_research_signal_runtime import adapter

from composition_isolated import SourceGuard
from signal_p1 import exact_saved


ROOT = Path(__file__).resolve().parents[2]
OUT = Path(r"\\FNOS\backtesting_archive\quant_research\tests\signal-adoption-20261101\terra")
FSTA_SNAPSHOT = Path(r"\\FNOS\backtesting_archive\quant_research\tests\signal-layer-20261101\inputs\fsta\manifest.json")
FSTA_IDENTITY = "1847067567812d81242b8d5871308f0ebffa5bdec258baa2d8c61ae95ec08433"
FSTA_REFS = {
    "result": "d81fd6679a1fcdffb1e9b99a226195e55f920367a155ebd69cd412342ff58979",
    "plan": "a2e27b6031d380b9f0549a53a2e0fa282372abf9ecb4b84b6334533efd682c7a",
    "designs": "4bf76b72d202fc2fd9a57d35c275766aed500fd7167ac7d5a8f86191d5cb0961",
    "source_audit": "26b05e427b4d7ac6699d453a2cd0497cc69f7d611681ad0cd51db2941c1d9bc5",
    "driver": "ecfd8292d62ba33c7697c345e1121561695b4914cdee52747491384a8b0e522e",
}
FSTA_INPUTS = ("raw_daily", "memberships", "state", "shibor", "daily_basic", "financial_indicator",
               "balance_sheet", "base_targets", "financial_targets", "prices")
FSTA_CODE = ("lanes/fsta.py", "lanes/fsta_definitions.py", "markets/weight_integrity.py",
             "markets/weight_account.py", "core/admission.py", "core/experiment.py")


def _ref(paths, digest):
    path = paths[digest]
    return {"path": str(path), "sha256": digest, "bytes": path.stat().st_size}


def _write_new(path, value):
    with path.open("x", encoding="utf-8", newline="\n") as stream:
        json.dump(value, stream, ensure_ascii=False, indent=2, allow_nan=False)
        stream.write("\n")


def freeze_environment():
    """Refuse an identity that cannot be reproduced by another interpreter."""
    identity = environment_identity()
    process = identity['process']
    if process['python_hash_seed'] != '0' or process['hash_probe'] != -2637581232760829914:
        raise ValueError('start Python with PYTHONHASHSEED=0 before freezing inputs')
    return identity


def engineering_output(path):
    """Python and CLI share the same independent NAS evidence-root boundary."""
    root = OUT.parents[1].resolve()
    relative = Path(path).resolve().relative_to(root)
    if len(relative.parts) < 2 or not relative.parts[0].startswith('signal-'):
        raise ValueError('output must be below an independent tests/signal-* engineering root')
    return root/relative.parts[0]


def freeze_aer(folder, *, cohort='cash_start_2026'):
    """Freeze the original A197 code and an actual saved-account cohort."""
    freeze_environment()
    engineering_output(folder)
    target, readback, receipt_path = folder/'freeze', folder/'freeze-readback', folder/'freeze-receipt.json'
    if target.exists() or readback.exists() or receipt_path.exists():
        raise FileExistsError('A197 freeze or readback already exists')
    store = CentralStore()
    material_sha = 'ab223ae0454db86bb2b61b1dc05d4e0462185c90d50d1edcc2a3466435668a9e'
    if cohort not in ('cash_start_2026', 'cash_start_2025'):
        raise ValueError('unselected A197 cohort')
    result_sha = '8eb312a89ee73bcdb0cc110dafedd94e4b4103c67f490e65e8e265bd98f8f50c'
    evidence_path = ROOT/'reports/all-lane-period-coverage-20261006/pilot-aer/c85/A197-01/cash_start_2026/evidence-map-v2.json'
    evidence_bytes = evidence_path.read_bytes()
    evidence = json.loads(evidence_bytes)
    cell = evidence['cells'][0]
    if evidence['item'] != 'A197-01' or cell['cohort'] != 'cash_start_2026':
        raise ValueError('original A197 evidence/cohort differs')
    if cohort == 'cash_start_2025':
        cross_path = ROOT/'reports/all-lane-period-coverage-20261006/pilot-aer/c117/AER220-02/cash_start_2025/evidence-map-v2.json'
        cross_bytes = cross_path.read_bytes()
        cross = json.loads(cross_bytes)
        if cross['cohort'] != cohort or cross['Base_owner'] != 'A197-01':
            raise ValueError('A197 positive-event result reference differs')
        result_sha = cross['original_Base_result_ref']['sha256']
    with store.batch_connections():
        prelim = store.resolve_many([material_sha, result_sha])
        material, result = (json.loads(prelim[digest].read_bytes()) for digest in (material_sha, result_sha))
        if result['item_id'] != 'A197-01' or result['design']['formula_key'] != 'a197_factor_equivalent_one_day_tracking_cost_v1':
            raise ValueError('original A197 formula differs')
        catalog_sha = material['catalog_ref']['sha256']
        catalog_path = store.resolve(catalog_sha)
        catalog = json.loads(catalog_path.read_bytes())
        original = material['original_definition']['definition']['candidate']
        code_sha = original['entrypoint']['sha256']
        expected_code = evidence['original_definition_identity']['original_code_ref']['sha256']
        if code_sha != expected_code or catalog['base_targets_ref']['sha256'] != material['base_targets_ref']['sha256']:
            raise ValueError('A197 original source or Base identity differs')
        risk_rows = [r for r in cell['source_refs'] if 'risk_returns_ref-' in r['path']]
        if len(risk_rows) != 1:
            raise ValueError('A197 extended return source is ambiguous')
        raw_inputs = {'base': material['base_targets_ref']['sha256'], 'returns': risk_rows[0]['sha256']}
        paths = {**result['accounts'], **result['base_accounts']}
        manifests = store.resolve_many(row['manifest_sha256'] for row in paths.values())
        accounts = {}
        for role, row in paths.items():
            saved = json.loads(manifests[row['manifest_sha256']].read_bytes())
            if saved['identity'] != row['identity'] or (cohort == 'cash_start_2026' and cell['roles'][role]['account_id'] != row['account_id']):
                raise ValueError('A197 saved role identity differs: '+role)
            accounts[role] = {'account_id': row['account_id'], 'manifest_sha256': row['manifest_sha256'],
                              'identity': saved['identity'], 'tables': saved['tables']}
        period = catalog['cohorts'][cohort]
        saved_provider = period['providers'][catalog['items']['A197-01']['providers']['candidate']]
        control_provider = period['providers'][catalog['items']['A197-01']['providers']['no_correlation']]
        original_refs = {'material': material_sha, 'result': result_sha, 'catalog': catalog_sha, 'code': code_sha,
                         'candidate_provider_targets': saved_provider['target_ref']['sha256'],
                         'candidate_provider_receipt': saved_provider['receipt_ref']['sha256'],
                         'control_provider_targets': control_provider['target_ref']['sha256'],
                         'control_provider_receipt': control_provider['receipt_ref']['sha256']}
        needed = [*original_refs.values(), *raw_inputs.values()]
        needed += [row['tables'][name]['sha256'] for row in accounts.values()
                   for name in ('frozen_targets', 'formation_receipt')]
        resolved = {**prelim, catalog_sha: catalog_path, **manifests, **store.resolve_many(needed)}
        for row in accounts.values():
            row['manifest_ref'] = _ref(resolved, row['manifest_sha256'])
            for name in ('frozen_targets', 'formation_receipt'):
                row['tables'][name]['reference'] = _ref(resolved, row['tables'][name]['sha256'])
    window = catalog['cohorts'][cohort]['window']
    raw_receipt = pd.read_parquet(resolved[original_refs['candidate_provider_receipt']])
    retained = int(raw_receipt.information_retained.eq(True).sum())
    if cohort == 'cash_start_2025' and retained == 0:
        raise ValueError('positive-event cohort has no original retained decisions')
    contract = {'schema': 1, 'item_id': 'A197-01', 'baseline_commit': '15ed27e98ce2c9ecf1b6b91367bbe49a7dd519ad',
        'scope': 'Engineering reproduction only; no research dispatch, NAV replay or publication.',
        'original_definition': result['design'], 'inputs': {name: _ref(resolved, digest) for name, digest in raw_inputs.items()},
        'formats': {name: {'format': 'parquet'} for name in raw_inputs},
        'original_refs': {name: _ref(resolved, digest) for name, digest in original_refs.items()},
        'execution_codes': original['config']['execution_codes'], 'output_columns': catalog['codes'],
        'accounts': accounts, 'cohort': {**window, 'name': cohort, 'sessions': len(raw_receipt), 'initial_cash': 50000},
        'original_roles': {'candidate': 'information', 'control': 'no_correlation', 'reverse': 'deployed_base'},
        'base': 'original deployed daily targets; reverse maps to Base, not sign reversal',
        'environment': environment_identity(), 'shared_runtime': runtime_identity(),
        'validation': {'original_and_saved': 'Exact original generator, two prepared roles, all saved role paths, receipts, decisions and applicable implementation.',
            'qualification': f'Original {cohort} information retained decisions: {retained}; historical exposure and scientific gates remain.',
            'account': 'Nine signal/control/reverse paths and three deployed Base paths; saved N only, no replay.',
            'timing': 'Same original Base and extended return library, same two jointly risk-capped roles; coordinated AB/BA/AB.',
            'gates': {'maintained_code_B_over_A_max': .50, 'steps_B_over_A_max': .70,
                      'active_duplicate_responsibilities_B_over_A_max': .50, 'median_time_B_over_A_max': .95,
                      'each_time_B_over_A_max': 1.10, 'process_tree_rss_B_over_A_max': 1.10},
            'stop': 'Missing or mismatching original source, cohort, account, role, or exact output blocks this case; no new oracle or replay.'}}
    target.mkdir(parents=True)
    _write_new(target/'contract.json', contract)
    (target/'original-evidence-map.json').write_bytes(evidence_bytes)
    if cohort == 'cash_start_2025':
        (target/'original-result-cross-reference.json').write_bytes(cross_bytes)
    archive = store.freeze_tree(target)
    store.restore_tree(archive['sha256'], readback)
    names = ['contract.json', 'original-evidence-map.json'] + (['original-result-cross-reference.json'] if cohort == 'cash_start_2025' else [])
    for name in names:
        if (target/name).read_bytes() != (readback/name).read_bytes():
            raise ValueError('archive/readback differs: '+name)
    _write_new(receipt_path, {'schema': 1, 'status': 'passed', 'archive': archive, 'restored_to': str(readback),
                             'contract_sha256': file_hash(readback/'contract.json'), 'account_paths': len(accounts),
                             'signal_roles': ['information', 'no_correlation'], 'observed_retained_decisions': retained})
    print(json.dumps({'status': 'frozen', 'contract': str(target/'contract.json'), 'archive': archive,
                      'account_paths': len(accounts)}))


def freeze_emn(folder, *, item_id='EMN54-01'):
    """Freeze EMN54's original 501-session account cohort and input identity."""
    freeze_environment()
    engineering_output(folder)
    target, readback, receipt_path = folder/'freeze', folder/'freeze-readback', folder/'freeze-receipt.json'
    if target.exists() or readback.exists() or receipt_path.exists():
        raise FileExistsError('EMN54 freeze or readback already exists')
    store = CentralStore()
    snapshot_path = Path('D:/bt_shared_data/quant_research/round6-emn-snapshots-v1/stocks/manifest.json')
    manifest_bytes = snapshot_path.read_bytes()
    snapshot = json.loads(manifest_bytes)
    inputs = ('balance_detail', 'income_detail', 'income', 'formation_features', 'quotes', 'quote_supplement')
    bundles = {'artifacts': 'c182356066aeca420c93f6acb62628bb978b807c34872fbae93cbae732f8d614',
               'code': '8b512b0ba309ed947566a331b3f47e2a333d66d0656ad06983a2addd79ca7dd9'}
    with store.batch_connections():
        bundle_paths = store.resolve_many(bundles.values())
        manifests = {name: json.loads(bundle_paths[digest].read_bytes()) for name, digest in bundles.items()}
        files = manifests['artifacts']['files']
        plan_sha = files['campaign/equity_market_neutral/plan.json']['sha256']
        result_sha = files['campaign/equity_market_neutral/items/'+item_id+'/result.json']['sha256']
        prelim = store.resolve_many([plan_sha, result_sha])
        plan, result = (json.loads(prelim[digest].read_bytes()) for digest in (plan_sha, result_sha))
        if result['item_id'] != item_id or item_id not in plan['strategy_keys']:
            raise ValueError('historical EMN plan and result differ')
        identity = canonical_hash(snapshot)
        if result['accounts']['candidate']['identity']['sources']['stocks'] != identity:
            raise ValueError('historical EMN snapshot identity differs')
        paths = {**result['accounts'], **result['base_accounts']}
        account_manifests = store.resolve_many(row['manifest_sha256'] for row in paths.values())
        accounts = {}
        for role, row in paths.items():
            saved = json.loads(account_manifests[row['manifest_sha256']].read_bytes())
            if saved['identity'] != row['identity']:
                raise ValueError('historical EMN account identity differs: '+role)
            accounts[role] = {'account_id': row['account_id'], 'manifest_sha256': row['manifest_sha256'],
                              'identity': saved['identity'], 'tables': saved['tables']}
        original = {'plan': plan_sha, 'result': result_sha,
                    'campaign': manifests['code']['files']['tools/research/round6-emn/campaign.py']['sha256'],
                    'provider': manifests['code']['files']['tools/research/round6-emn/provider.py']['sha256']}
        if original['campaign'] != plan['research_policy']['candidate_script_ref']['sha256']:
            raise ValueError('original campaign source differs')
        original['stocks'] = plan['code_files']['lanes/stocks.py']
        needed = [*original.values(), *(snapshot['entries'][name]['sha256'] for name in inputs)]
        needed += [row['tables'][name]['sha256'] for row in accounts.values()
                   for name in ('frozen_targets', 'formation_receipt')]
        resolved = {**bundle_paths, **prelim, **account_manifests, **store.resolve_many(needed)}
        for row in accounts.values():
            row['manifest_ref'] = _ref(resolved, row['manifest_sha256'])
            for name in ('frozen_targets', 'formation_receipt'):
                row['tables'][name]['reference'] = _ref(resolved, row['tables'][name]['sha256'])
    contract = {'schema': 1, 'item_id': item_id, 'strategy_key': plan['strategy_keys'][item_id],
        'baseline_commit': '15ed27e98ce2c9ecf1b6b91367bbe49a7dd519ad',
        'scope': 'Engineering reproduction only; no research dispatch, NAV replay or publication.',
        'original_definition': result['design'], 'inputs': {name: _ref(resolved, snapshot['entries'][name]['sha256']) for name in inputs},
        'formats': {name: {'format': 'parquet'} for name in inputs}, 'snapshot_identity': identity,
        'original_refs': {name: _ref(resolved, digest) for name, digest in original.items()},
        'original_roles': plan['target_directions'], 'accounts': accounts, 'account_jobs': plan['account_jobs'],
        'base': 'original EMN42-B1 50-name frozen targets and three native account scenarios',
        'cohort': {'start': '2024-03-26', 'end': '2026-04-21', 'sessions': 501, 'initial_cash': plan['initial_cash']},
        'environment': environment_identity(), 'shared_runtime': runtime_identity(),
        'validation': {'original_and_saved': 'Exact original and saved targets, receipts, decision dates and any bound implementation across all roles.',
            'input': 'Original admitted stocks snapshot identity; distinct later 2020 cohort must not substitute this identity.',
            'account': 'Seven signal role paths and three true Base paths, saved N only, no account replay.',
            'timing': 'Same frozen raw tables and original 25 decisions, three roles, preparation and public output; coordinated AB/BA/AB.',
            'gates': {'maintained_code_B_over_A_max': .50, 'steps_B_over_A_max': .70,
                      'active_duplicate_responsibilities_B_over_A_max': .50, 'median_time_B_over_A_max': .95,
                      'each_time_B_over_A_max': 1.10, 'process_tree_rss_B_over_A_max': 1.10},
            'stop': 'Missing or mismatching original source, cohort, account, role, or exact output blocks this case; no new oracle or replay.'}}
    target.mkdir(parents=True)
    _write_new(target/'contract.json', contract)
    (target/'stocks-manifest.json').write_bytes(manifest_bytes)
    archive = store.freeze_tree(target)
    store.restore_tree(archive['sha256'], readback)
    for name in ('contract.json', 'stocks-manifest.json'):
        if (target/name).read_bytes() != (readback/name).read_bytes():
            raise ValueError('archive/readback differs: '+name)
    _write_new(receipt_path, {'schema': 1, 'status': 'passed', 'archive': archive, 'restored_to': str(readback),
                             'contract_sha256': file_hash(readback/'contract.json'), 'account_paths': len(accounts),
                             'signal_roles': list(plan['target_directions'])})
    print(json.dumps({'status': 'frozen', 'contract': str(target/'contract.json'), 'archive': archive,
                      'account_paths': len(accounts)}))


def freeze_fire(folder, *, item_id='FIRE57-03'):
    """Freeze the historical FIRE57 input/roles, before its src recipe exists."""
    freeze_environment()
    engineering_output(folder)
    target, readback = folder / 'freeze', folder / 'freeze-readback'
    receipt_path = folder / 'freeze-receipt.json'
    if target.exists() or readback.exists() or receipt_path.exists():
        raise FileExistsError('FIRE57 freeze or readback already exists')
    store = CentralStore()
    bundles = {
        'artifacts': 'd60245aa7bd0b3b526112cd7bf965ccd2d7c81895b3d0f8c4ac1a8ffd539aa37',
        'code': 'e1f14a92cabe17f182ca9514cce84ede0bdd28788981f71f648d7a7038ea0890',
        'fire55_code': '2b6a7ee26abe8ba65cc5663f9d6275d5782b529c787826284e4c36f3bcf8bba0',
        'fire56_code': '8fbd32f739e51a35d4164067621c68f084894a47229de83b7b35b9b59beea4dc',
    }
    snapshot_root = Path('D:/bt_shared_data/quant_research/round5-fire-snapshots-v3')
    snapshots = {name: json.loads((snapshot_root / name / 'manifest.json').read_bytes())
                 for name in ('stocks', 'fire')}
    inputs = ('balance_detail', 'income_detail', 'income', 'cashflow', 'indicator',
              'eps_supplement', 'formation_features', 'quotes')
    if item_id != 'FIRE57-03':
        inputs += ('dividend', 'quote_supplement')
    with store.batch_connections():
        bundle_paths = store.resolve_many(bundles.values())
        manifests = {name: json.loads(bundle_paths[digest].read_bytes()) for name, digest in bundles.items()}
        files = manifests['artifacts']['files']
        plan_sha = files['campaign/bank_fire_cashflow/plan.json']['sha256']
        result_sha = files['campaign/bank_fire_cashflow/items/'+item_id+'/result.json']['sha256']
        prelim = store.resolve_many([plan_sha, result_sha])
        plan, result = (json.loads(prelim[digest].read_bytes()) for digest in (plan_sha, result_sha))
        if result['item_id'] != item_id or item_id not in plan['strategy_keys']:
            raise ValueError('historical plan and result disagree')
        sources = {name: canonical_hash(snapshot) for name, snapshot in snapshots.items()}
        if any(result['accounts']['candidate']['identity']['sources'][name] != digest
               for name, digest in sources.items()):
            raise ValueError('historical input snapshot identity differs')
        paths = {**result['accounts'], **result['base_accounts']}
        account_manifests = store.resolve_many(row['manifest_sha256'] for row in paths.values())
        accounts = {}
        for role, row in paths.items():
            saved = json.loads(account_manifests[row['manifest_sha256']].read_bytes())
            if saved['identity'] != row['identity']:
                raise ValueError('historical account identity differs: ' + role)
            accounts[role] = {'account_id': row['account_id'], 'manifest_sha256': row['manifest_sha256'],
                              'identity': saved['identity'], 'tables': saved['tables']}
        original = {
            'plan': plan_sha, 'result': result_sha,
            'study': manifests['code']['files']['study_v3.py']['sha256'],
            'checkpoint': manifests['code']['files']['source_checkpoint_v2.py']['sha256'],
            'prior55': manifests['fire55_code']['files']['study.py']['sha256'],
            'prior56': manifests['fire56_code']['files']['study.py']['sha256'],
            'source_frame': files['source-frame-v2.parquet']['sha256'],
            'source_audit': files['source-checkpoint-audit-v2.json']['sha256'],
            'target_preflight': files['target-preflight-v3.json']['sha256'],
        }
        if original['study'] != plan['research_policy']['study_ref']['sha256'] or original['source_frame'] != plan['research_policy']['source_frame_ref']['sha256']:
            raise ValueError('source and historical policy are not bound')
        code = {name: plan['code_files'][name] for name in ('lanes/stocks.py', 'lanes/fire_complements.py')}
        raw_inputs = {name: snapshots['stocks']['entries'][name]['sha256'] for name in inputs}
        if item_id != 'FIRE57-03':
            raw_inputs['fire_market'] = snapshots['fire']['entries']['market.json']['sha256']
        needed = [*original.values(), *code.values(), *raw_inputs.values()]
        needed += [account['tables'][name]['sha256'] for role, account in accounts.items()
                   if not role.startswith('base:') for name in ('frozen_targets', 'formation_receipt')]
        resolved = {**bundle_paths, **prelim, **account_manifests, **store.resolve_many(needed)}
        for role, account in accounts.items():
            account['manifest_ref'] = _ref(resolved, account['manifest_sha256'])
            if not role.startswith('base:'):
                for name in ('frozen_targets', 'formation_receipt'):
                    account['tables'][name]['reference'] = _ref(resolved, account['tables'][name]['sha256'])
        references = {name: _ref(resolved, digest) for name, digest in raw_inputs.items()}
        frozen_original = {name: _ref(resolved, digest) for name, digest in original.items()}
        frozen_code = {name: _ref(resolved, digest) for name, digest in code.items()}
    contract = {'schema': 1, 'item_id': item_id, 'strategy_key': plan['strategy_keys'][item_id],
        'baseline_commit': '15ed27e98ce2c9ecf1b6b91367bbe49a7dd519ad',
        'scope': 'Engineering reproduction only; no research dispatch, NAV replay or publication.',
        'original_definition': result['design'], 'inputs': references,
        'formats': {name: {'format': 'json' if name == 'fire_market' else 'parquet'} for name in references},
        'snapshot_identities': sources, 'original_refs': frozen_original, 'shared_original_refs': frozen_code,
        'original_roles': plan['target_directions'], 'accounts': accounts,
        'account_jobs': plan['account_jobs'], 'base': 'original stateful deployed account',
        'cohort': {'start': '2022-01-04', 'end': '2025-12-31', 'sessions': 969, 'initial_cash': plan['initial_cash']},
        'environment': environment_identity(), 'shared_runtime': runtime_identity(),
        'validation': {'original_and_saved': 'All four original roles; exact target, receipt, decision and bound implementation.',
            'input': 'Original admitted stocks tables through public preparation; original source-only frame is a separate intermediate comparator.',
            'account': '16 signal-role paths and five deployed Base paths; saved N only, no account replay.',
            'timing': 'Same frozen raw inputs, four roles, preparation and public output; AB/BA/AB, coordinated, no final run during construction.',
            'gates': {'maintained_code_B_over_A_max': .50, 'steps_B_over_A_max': .70,
                      'active_duplicate_responsibilities_B_over_A_max': .50, 'median_time_B_over_A_max': .95,
                      'each_time_B_over_A_max': 1.10, 'process_tree_rss_B_over_A_max': 1.10},
            'stop': 'Missing or mismatching original source, cohort, account, role, or exact output blocks this case; no new oracle or replay.'}}
    target.mkdir(parents=True)
    _write_new(target / 'contract.json', contract)
    for name in snapshots:
        (target / (name + '-manifest.json')).write_bytes((snapshot_root / name / 'manifest.json').read_bytes())
    archive = store.freeze_tree(target)
    store.restore_tree(archive['sha256'], readback)
    for name in ('contract.json', 'stocks-manifest.json', 'fire-manifest.json'):
        if (target / name).read_bytes() != (readback / name).read_bytes():
            raise ValueError('archive/readback differs: ' + name)
    _write_new(receipt_path, {'schema': 1, 'status': 'passed', 'archive': archive,
        'restored_to': str(readback), 'contract_sha256': file_hash(readback / 'contract.json'),
        'account_paths': len(accounts), 'signal_roles': list(plan['target_directions'])})
    print(json.dumps({'status': 'frozen', 'contract': str(target / 'contract.json'),
                      'archive': archive, 'account_paths': len(accounts)}))


def freeze_fire_raw(folder, case_contract):
    """Bind the original checkpoint's complete snapshot and historical sources."""
    engineering_output(folder)
    destination, readback, receipt = folder/'raw-freeze', folder/'raw-freeze-readback', folder/'raw-freeze-receipt.json'
    if destination.exists() or readback.exists() or receipt.exists():
        raise FileExistsError('FIRE raw source freeze already exists')
    contract = json.loads(case_contract.read_bytes())
    store = CentralStore()
    plan = json.loads(store.resolve(contract['original_refs']['plan']['sha256']).read_bytes())
    snapshot_root = Path('D:/bt_shared_data/quant_research/round5-fire-snapshots-v3')
    manifests = {name: json.loads((snapshot_root/name/'manifest.json').read_bytes()) for name in ('stocks', 'fire')}
    for name, manifest in manifests.items():
        if canonical_hash(manifest) != contract['snapshot_identities'][name]:
            raise ValueError('FIRE raw snapshot identity differs: '+name)
    code_names = ('lanes/stocks.py', 'lanes/fire_complements.py', 'lanes/fire_reference.py',
                  'lanes/adapters.py', 'adapters/market_inputs.py', 'adapters/storage.py',
                  'core/experiment.py', 'core/admission.py', 'markets/book.py', 'lanes/capital.py')
    code = {name: plan['code_files'][name] for name in code_names}
    needed = [*code.values(), *(entry['sha256'] for manifest in manifests.values() for entry in manifest['entries'].values())]
    with store.batch_connections():
        paths = store.resolve_many(needed)
    record = {'schema': 1, 'case_contract_sha256': file_hash(case_contract),
              'snapshots': {name: {'identity': contract['snapshot_identities'][name],
                  'entries': {key: _ref(paths, entry['sha256']) for key, entry in manifest['entries'].items()}}
                  for name, manifest in manifests.items()},
              'source': {name: _ref(paths, digest) for name, digest in code.items()},
              'checkpoint': contract['original_refs']['checkpoint'], 'prior55': contract['original_refs']['prior55'],
              'frozen_intermediate': contract['original_refs']['source_frame'],
              'method': 'Execute original checkpoint statements before the first output write, then compare to the independently saved original intermediate; no account replay.'}
    destination.mkdir(parents=True)
    _write_new(destination/'contract.json', record)
    archive = store.freeze_tree(destination)
    store.restore_tree(archive['sha256'], readback)
    if (destination/'contract.json').read_bytes() != (readback/'contract.json').read_bytes():
        raise ValueError('FIRE raw contract readback differs')
    _write_new(receipt, {'schema': 1, 'archive': archive, 'contract_sha256': file_hash(readback/'contract.json')})
    print(json.dumps({'status': 'frozen', 'contract': str(destination/'contract.json'), 'archive': archive}))


def freeze_fsta(folder, *, item_id='FSTA05-02', result_ref=None):
    """Resolve the original plan, snapshot, source and every saved role before B exists."""
    freeze_environment()
    engineering_output(folder)
    target = folder / "freeze"
    readback = folder / "freeze-readback"
    receipt_path = folder / "freeze-receipt.json"
    if target.exists() or readback.exists() or receipt_path.exists():
        raise FileExistsError("FSTA freeze or readback already exists; retain and inspect it")

    manifest_bytes = FSTA_SNAPSHOT.read_bytes()
    snapshot = json.loads(manifest_bytes)
    if canonical_hash(snapshot) != FSTA_IDENTITY:
        raise ValueError("historical snapshot identity differs")

    original_refs = {**FSTA_REFS}
    if result_ref is not None:
        original_refs['result'] = result_ref['sha256']
    store = CentralStore()
    with store.batch_connections():
        refs = store.resolve_many(original_refs.values())
        result = json.loads(refs[original_refs["result"]].read_bytes())
        plan = json.loads(refs[FSTA_REFS["plan"]].read_bytes())
        audit = json.loads(refs[FSTA_REFS["source_audit"]].read_bytes())
        if result["item_id"] != item_id or item_id not in plan["strategy_keys"]:
            raise ValueError("original result and plan do not identify the selected FSTA definition")
        if audit["source_identity"]["fsta"] != FSTA_IDENTITY or plan["source_identities"]["fsta"] != FSTA_IDENTITY:
            raise ValueError("plan/source audit and original snapshot disagree")
        paths_by_role = {**result["accounts"], **result["base_accounts"]}
        manifests = store.resolve_many(row["manifest_sha256"] for row in paths_by_role.values())
        accounts = {}
        for role, account in paths_by_role.items():
            digest = account["manifest_sha256"]
            saved = json.loads(manifests[digest].read_bytes())
            if saved["identity"] != account["identity"] or saved["identity"]["sources"]["fsta"] != FSTA_IDENTITY:
                raise ValueError("saved account identity differs: " + role)
            accounts[role] = {"account_id": account["account_id"], "manifest_sha256": digest,
                              "identity": saved["identity"], "tables": saved["tables"]}

        required_roles = set(plan["target_directions"])
        if required_roles != {"candidate", "control", "reverse", "random", "financial", "bank"}:
            raise ValueError("unexpected original signal roles")
        digests = [snapshot["entries"][name]["sha256"] for name in FSTA_INPUTS]
        digests += [plan["code_files"][name] for name in FSTA_CODE]
        digests += [account["tables"][name]["sha256"] for account in accounts.values()
                    for name in ("frozen_targets", "formation_receipt")]
        resolved = {**refs, **manifests, **store.resolve_many(digests)}
        inputs = {name: _ref(resolved, snapshot["entries"][name]["sha256"]) for name in FSTA_INPUTS}
        source = {name: _ref(resolved, plan["code_files"][name]) for name in FSTA_CODE}
        for account in accounts.values():
            account["manifest_ref"] = _ref(resolved, account["manifest_sha256"])
            for name in ("frozen_targets", "formation_receipt"):
                account["tables"][name]["reference"] = _ref(resolved, account["tables"][name]["sha256"])

    contract = {
        "schema": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "scope": "Engineering reproduction only; no research dispatch, NAV replay, or publication.",
        "item_id": item_id,
        "strategy_key": plan['strategy_keys'][item_id],
        "baseline_commit": "15ed27e98ce2c9ecf1b6b91367bbe49a7dd519ad",
        "original_definition": result["design"],
        "source_identity": FSTA_IDENTITY,
        "snapshot_manifest_sha256": file_hash(FSTA_SNAPSHOT),
        "frozen_original_refs": {key: _ref(resolved, digest) for key, digest in original_refs.items()},
        "inputs": inputs,
        "formats": {name: {"format": "parquet"} for name in FSTA_INPUTS},
        "original_computation_dependencies": source,
        "original_plan_code_files": plan["code_files"],
        "original_roles": plan["target_directions"],
        "accounts": accounts,
        "cohort": {"start": plan["research_policy"]["start"], "end": plan["research_policy"]["end"],
                   "initial_cash": plan["initial_cash"]},
        "base": plan["research_policy"]["base_id"],
        "research_policy": plan["research_policy"],
        "environment": environment_identity(),
        "shared_runtime": runtime_identity(),
        "pre_change_signal_sources": adapter.source_identity(shared_preparation=True),
        "validation": {
            "original_and_saved": "Exact original and saved targets, receipts, decision dates, implementation where bound, for all six signal roles.",
            "original_account_implementation": "unknown: no implementation_check in saved identities; compare original function declaration separately",
            "new_process": "New preparation through SignalBundle in a frozen-src-only process; tools and CAS source execution forbidden.",
            "account": "Reuse verified saved account evidence; no NAV replay.",
            "timing": "Same admitted snapshot and six roles; include input read, original preparation or public B preparation, mechanism and legacy output. Three ordered AB/BA/AB pairs; no final run before Root coordination.",
            "rss": "Simultaneously sample parent and all own descendants; B/A <= 1.10.",
            "cost": "Actual calculation/preparation/helper closures and amortized shared code; report AST/effective lines, activity and required steps, including unknown original human baseline.",
            "gates": {"maintained_code_B_over_A_max": 0.50, "steps_B_over_A_max": 0.70,
                      "active_duplicate_responsibilities_B_over_A_max": 0.50,
                      "median_time_B_over_A_max": 0.95, "each_time_B_over_A_max": 1.10,
                      "process_tree_rss_B_over_A_max": 1.10},
            "stop": "Stop affected path for missing or mismatched source, input, account, role or exact output; never generate a replacement golden or replay a saved account.",
        },
    }
    target.mkdir(parents=True)
    (target / "original-snapshot-manifest.json").write_bytes(manifest_bytes)
    _write_new(target / "contract.json", contract)
    archive = store.freeze_tree(target)
    store.restore_tree(archive["sha256"], readback)
    for name in ("contract.json", "original-snapshot-manifest.json"):
        if (target / name).read_bytes() != (readback / name).read_bytes():
            raise ValueError("archive/readback differs: " + name)
    receipt = {"schema": 1, "status": "passed", "archive": archive,
               "restored_to": str(readback), "files": {name: file_hash(readback / name)
                   for name in ("contract.json", "original-snapshot-manifest.json")},
               "saved_account_implementation_bindings": "not present; unresolved"}
    _write_new(receipt_path, receipt)
    print(json.dumps({"status": "frozen", "contract": str(target / "contract.json"),
                      "archive": archive, "roles": len(accounts)}, ensure_ascii=False))


def freeze_trend(folder, ledger_record):
    """Recover the selected original trial, never reconstruct a historical request."""
    freeze_environment()
    engineering_output(folder)
    store = CentralStore()
    trial = json.loads(Path(ledger_record).read_bytes())['trial']
    with store.batch_connections():
        bundle = json.loads(store.resolve(trial['artifact_manifest_ref']['sha256']).read_bytes())
        files = bundle['files']
        request = json.loads(store.resolve(files['request.json']['sha256']).read_bytes())
        assert request['trial']['trial_id'] == trial['trial_id']
        gate_ref = request['trial']['candidate']['config']['admission_ref']
        gate = json.loads(store.resolve(gate_ref['sha256']).read_bytes())
        runtime = json.loads(store.resolve(gate['runtime_ref']['sha256']).read_bytes())
        refs = {'request': files['request.json'], 'admission': gate_ref, 'runtime': gate['runtime_ref'],
                **{key: runtime['sources'][key] for key in ('quotes', 'events', 'calendar', 'event_proofs')}}
        resolved = store.resolve_many(r['sha256'] for r in refs.values())
        inputs = {key: _ref(resolved, ref['sha256']) for key, ref in refs.items()}
        accounts = json.loads(store.resolve(files['accounts.json']['sha256']).read_bytes())['accounts']
        for name, row in accounts.items():
            matches = [ref for path, ref in files.items() if path.endswith('/'+row['account_id']+'/manifest.json')]
            if len(matches) != 1:
                raise ValueError('ambiguous original trend account manifest: '+name)
            saved = json.loads(store.resolve(matches[0]['sha256']).read_bytes())
            assert saved['identity'] == row['identity']
            row.update(manifest_sha256=matches[0]['sha256'], tables=saved['tables'])
            for table in row['tables'].values():
                if table.get('sha256'):
                    path = store.resolve(table['sha256'])
                    table['reference'] = {'path': str(path), 'sha256': table['sha256'], 'bytes': path.stat().st_size}
    contract = {'schema': 1, 'item_id': trial['trial_id'], 'original_definition': request['experiment'],
        'inputs': inputs, 'formats': {key: {'format': 'parquet' if key == 'quotes' else 'json'} for key in inputs},
        'accounts': accounts, 'cohort': request['window'], 'environment': environment_identity(),
        'shared_runtime': runtime_identity(), 'original_bundle': trial['artifact_manifest_ref'],
        'selection_ledger': {'path': str(ledger_record), 'sha256': file_hash(ledger_record)},
        'scope': 'Original trial cohort recovered from central archive; no synthesized request, NAV replay or publication.'}
    target, readback = folder/'freeze', folder/'freeze-readback'
    target.mkdir(parents=True, exist_ok=False)
    _write_new(target/'contract.json', contract)
    from composition_release import archive_readback
    receipt = archive_readback(target, readback)
    _write_new(folder/'freeze-receipt.json', {**receipt, 'contract_sha256': file_hash(target/'contract.json')})


def compare_original(original, outputs):
    """Compare frozen old functions and public signal outputs, without weakening dtypes."""
    if set(original) != set(outputs):
        raise ValueError('original and new roles differ')
    checks = {}
    for role, (old_target, old_detail) in original.items():
        target, details = outputs[role]
        pd.testing.assert_frame_equal(target, old_target, check_exact=True, check_dtype=True)
        pd.testing.assert_frame_equal(details['receipt'], old_detail['receipt'], check_exact=True, check_dtype=True)
        pd.testing.assert_index_equal(details['decisions'], old_detail['decisions'], exact=True)
        for field in ('implementation', 'decision_mode', 'mode'):
            if ((field in details) != (field in old_detail) or details.get(field) != old_detail.get(field)):
                raise AssertionError(role + ': original ' + field + ' differs')
        if 'trace' in old_detail:
            trace = details['trace']
            missing = set(trace.columns) - set(old_detail['trace'].columns)
            if missing:
                raise AssertionError(f'{role}: original trace lacks {sorted(missing)}')
            pd.testing.assert_frame_equal(trace, old_detail['trace'][list(trace.columns)], check_exact=True, check_dtype=True)
        if 'formation_trace' in old_detail:
            pd.testing.assert_frame_equal(details['formation_trace'], old_detail['formation_trace'], check_exact=True, check_dtype=True)
        checks[role] = {'original_targets_receipt_decisions_trace': 'exact',
                        'original_implementation': ('exact' if 'implementation' in old_detail else 'not returned')}
    return checks


def compare_saved(outputs, accounts, role_for_path, store):
    """Use saved tables where available and the original wide-frame identity otherwise."""
    if set(role_for_path) != set(accounts):
        raise ValueError('saved role paths do not match original jobs and Base scenarios')
    saved = {}
    for path, role in role_for_path.items():
        target, details = outputs[role]
        account = accounts[path]
        tables = account['tables']
        if 'frozen_targets' in tables and 'formation_receipt' in tables:
            for name, actual in [('frozen_targets', target), ('formation_receipt', details['receipt'])]:
                reference = tables[name]['reference']
                expected = pd.read_parquet(store.resolve(reference['sha256']))
                if name == 'frozen_targets' and actual.index.name == 'formation_date' and 'formation_date' in expected.columns:
                    actual = actual.reset_index()
                exact_saved(actual, expected)
            representation = 'saved tables exact'
        else:
            if (frame_identity(target) != account['identity']['targets'] or
                    frame_identity(details['receipt']) != account['identity']['formation_receipt']):
                raise AssertionError(path + ': saved target/receipt identity differs')
            representation = 'saved wide-frame identities exact'
        # Historical account JSON stored a list, not the index name/dtype.
        # The richer index contract is separately checked against the original.
        if list(details['decisions']) != list(pd.DatetimeIndex(account['identity']['decision_dates'])):
            raise AssertionError(path + ': saved decision dates differ')
        bound = account['identity'].get('implementation_check')
        if bound and bound.get('declaration') != details.get('implementation'):
            raise AssertionError(path + ': saved implementation declaration differs')
        saved[path] = {'targets_receipt_decisions': representation,
                       'implementation_binding': ('exact' if bound else 'absent')}
    return saved


def signatures_for(outputs):
    return {role: {key: adapter.fingerprint(value) for key, value in
        [('targets', target), ('receipt', details['receipt']), ('decisions', details['decisions']),
         ('implementation', details.get('implementation', {}))]}
        for role, (target, details) in outputs.items()}


def specification_record(contract, named_specs, *, shared_preparation):
    bodies = []
    for role, spec in named_specs:
        body = asdict(spec)
        body['mechanism'] = spec.mechanism.__module__ + '.' + spec.mechanism.__name__
        body['preparation'] = spec.preparation.__module__ + '.' + spec.preparation.__name__
        bodies.append({'role': role, 'spec': body})
    spec = named_specs[0][1]
    if any(other.code_files != spec.code_files or other.limitations != spec.limitations for _, other in named_specs):
        raise ValueError('shared specification identity differs')
    return {'schema': 1, 'expected_definitions': 1, 'shared_preparation': shared_preparation, 'code_files': spec.code_files,
        'samples': [{'item_id': contract['item_id'], 'view': adapter.fingerprint([contract['inputs'], contract['formats']]),
                     'references': contract['inputs'], 'formats': contract['formats'], 'limitations': spec.limitations,
                     'specs': bodies}]}



def load_contract(contract_path, receipt_path):
    """Verify the exact archive readback and frozen execution environment."""
    receipt = json.loads(receipt_path.read_bytes())
    digest = receipt.get('contract_sha256') or receipt.get('files', {}).get('contract.json')
    if file_hash(contract_path) != digest:
        raise ValueError('frozen contract differs from archive readback')
    contract = json.loads(contract_path.read_bytes())
    if contract['environment'] != environment_identity() or contract['shared_runtime'] != runtime_identity():
        raise ValueError('frozen validation environment or shared runtime changed')
    if contract['item_id'].startswith('TREND'):
        # Outside either timed side, bind the provider's actual source graph to
        # the same admitted references used by the public B path.
        metadata = adapter.read_inputs({k: contract['inputs'][k] for k in ('request', 'admission', 'runtime')},
            {k: contract['formats'][k] for k in ('request', 'admission', 'runtime')}, ()).values
        request, gate, runtime = metadata['request'], metadata['admission'], metadata['runtime']
        providers = [request['trial']['candidate'], *request['trial']['controls'].values()]
        refs = contract['inputs']
        if (any(p['config']['admission_ref']['sha256'] != refs['admission']['sha256'] for p in providers) or
            gate['runtime_ref']['sha256'] != refs['runtime']['sha256'] or
            any(runtime['sources'][key]['sha256'] != refs[key]['sha256'] for key in ('quotes', 'events', 'calendar', 'event_proofs'))):
            raise ValueError('original and src trend input lineage differs')
    return contract


def saved_roles(case, contract):
    if case == 'fsta':
        plan = json.loads(CentralStore().resolve(contract['frozen_original_refs']['plan']['sha256']).read_bytes())
        roles = {job[0]: job[1] for job in plan['account_jobs']}
        roles.update({name: 'control' for name in contract['accounts'] if name.startswith('base:')})
        return contract['accounts'], roles
    if case == 'trend':
        accounts = {name: row for name, row in contract['accounts'].items() if not name.startswith('deployed:')}
        return accounts, {name: name.rsplit(':', 1)[0] for name in accounts}
    if case == 'aer':
        mapping = contract['original_roles']
        roles = {name+suffix: mapping[name] for name in ('candidate', 'control')
                 for suffix in ('', '_cost', '_delay')}
        return {name: contract['accounts'][name] for name in roles}, roles
    accounts = {name: row for name, row in contract['accounts'].items() if not name.startswith('base:')}
    return accounts, {job[0]: job[1] for job in contract['account_jobs']}


def load_fire_raw(contract_path, raw_path, receipt_path):
    if raw_path is None and receipt_path is None:
        return None
    if raw_path is None or receipt_path is None:
        raise ValueError('FIRE raw contract and archive receipt must both be supplied')
    receipt = json.loads(receipt_path.read_bytes())
    raw = json.loads(raw_path.read_bytes())
    if file_hash(raw_path) != receipt['contract_sha256'] or raw['case_contract_sha256'] != file_hash(contract_path):
        raise ValueError('FIRE raw input contract does not bind this frozen case')
    return raw


def validate(case, contract_path, receipt_path, attempt, prior_paths, *, raw_path=None, raw_receipt=None):
    """One lifecycle for source-pinned original, public B and saved evidence."""
    from signal_adoption_ab import run_side
    evidence_root = engineering_output(attempt)
    started = time.perf_counter()
    contract = load_contract(contract_path, receipt_path)
    raw = load_fire_raw(contract_path, raw_path, raw_receipt)
    if raw is not None and case != 'fire':
        raise ValueError('raw checkpoint applies only to FIRE')
    attempt.mkdir(parents=True, exist_ok=False)
    guard, original_import = SourceGuard(ROOT), builtins.__import__
    prior = [{'path': str(path), 'sha256': file_hash(path), 'bytes': path.stat().st_size} for path in prior_paths]
    validator_sha = file_hash(Path(__file__))
    ab_entry = ROOT/'tests/engineering/signal_adoption_ab.py'
    ab_sha = file_hash(ab_entry)
    try:
        old = run_side(case, contract, 'A', fire_raw=raw)
        def guarded_import(name, *args, **kwargs):
            if name == 'tools' or name.startswith('tools.'):
                guard.refused.append(name)
                raise AssertionError('new path imported tools')
            return original_import(name, *args, **kwargs)
        builtins.__import__ = guarded_import
        sys.setprofile(guard)
        new = run_side(case, contract, 'B')
        outputs = new['outputs']
        checks = compare_original(old['outputs'], outputs)
        accounts, roles = saved_roles(case, contract)
        saved = compare_saved(outputs, accounts, roles, CentralStore())
        extra = dict(old['extra'])
        if 'formation_state' in extra:
            if adapter.fingerprint(extra.pop('formation_state')) != adapter.fingerprint(new['explanation']['formation_state']):
                raise AssertionError('original formation selection state differs')
            extra['formation_state'] = 'exact across all retention roles and formations'
        if case == 'fire' and raw is not None:
            intermediate = extra.pop('raw_intermediate')
            exact_saved(intermediate, pd.read_parquet(raw['frozen_intermediate']['path']))
            extra['original_checkpoint_vs_saved_intermediate'] = 'exact'
            extra['raw_contract_sha256'] = file_hash(raw_path)
        if case == 'aer':
            generated = extra.pop('generated')
            raw_saved = {}
            for prefix in ('candidate', 'control'):
                role = contract['original_roles'][prefix]
                if prefix+'_provider_targets' in contract['original_refs']:
                    target_ref = contract['original_refs'][prefix+'_provider_targets']
                    receipt_ref = contract['original_refs'][prefix+'_provider_receipt']
                    exact_saved(generated[role].rename_axis('formation_date').reset_index(), pd.read_parquet(target_ref['path']))
                    saved_receipt = pd.read_parquet(receipt_ref['path'])
                    original_receipt = old['outputs'][role][1]['receipt']
                    if 'source_qualified' not in saved_receipt:
                        original_receipt = original_receipt.drop(columns=['source_qualified'], errors='ignore')
                    exact_saved(original_receipt, saved_receipt)
                    raw_saved[role] = 'original pre-adapter saved targets and receipts exact'
            extra['original_prepared_provider_checks'] = raw_saved
            if 'information_retained' in outputs['information'][1]['receipt']:
                extra['information_retained_decisions'] = int(outputs['information'][1]['receipt'].information_retained.eq(True).sum())
        specifications = specification_record(contract, new['specs'], shared_preparation=new['shared_preparation'])
        signatures = signatures_for(outputs)
        sys.setprofile(None)
        builtins.__import__ = original_import
        if file_hash(Path(__file__)) != validator_sha or file_hash(ab_entry) != ab_sha:
            raise ValueError('validation code changed during this run')
        _write_new(attempt/'specifications.json', specifications)
        _write_new(attempt/'result.json', {'schema': 1, 'status': 'partial',
            'reason': 'final integrated src-only, maintenance and performance gates remain',
            'contract_sha256': file_hash(contract_path), 'environment': environment_identity(),
            'prior': prior, 'validator_sha256': validator_sha,
            'ab_entry_sha256': ab_sha,
            'code_files': new['specs'][0][1].code_files, 'old_sources': old['old_sources'], 'extra': extra,
            'original_checks': checks, 'saved_account_checks': saved, 'signatures': signatures,
            'new_path_legacy_calls_refused': guard.refused,
            'new_path_executed_sources': {path: file_hash(path) for path in sorted(guard.executed)},
            'account_replay': False})
        print(json.dumps({'status': 'partial', 'case': case, 'original_roles_exact': len(checks),
                          'saved_role_paths_exact': len(saved), 'attempt': str(attempt)}))
    except Exception:
        sys.setprofile(None)
        builtins.__import__ = original_import
        _write_new(attempt/'failure.json', {'schema': 1, 'status': 'failed', 'traceback': traceback.format_exc(),
            'contract_sha256': file_hash(contract_path), 'code_files': adapter.source_identity(shared_preparation=case in ('fsta', 'fire', 'emn')),
            'prior': prior, 'validator_sha256': validator_sha, 'validator_final_sha256': file_hash(Path(__file__)),
            'ab_entry_sha256': ab_sha, 'ab_entry_final_sha256': file_hash(ab_entry),
            'new_path_legacy_calls_refused': guard.refused})
        raise
    finally:
        with (evidence_root/'commands.jsonl').open('a', encoding='utf-8') as stream:
            stream.write(json.dumps({'finished_at': datetime.now(timezone.utc).isoformat(), 'operation': 'validate',
                'case': case, 'contract': str(contract_path), 'attempt': str(attempt),
                'wall_seconds': time.perf_counter()-started, 'success': (attempt/'result.json').exists()})+'\n')

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=("freeze-fsta", "freeze-fire", "freeze-fire-raw", "freeze-emn", "freeze-aer", "validate-fsta", "validate-trend", "validate-fire", "validate-emn", "validate-aer", "run-side"))
    parser.add_argument('--contract', type=Path)
    parser.add_argument('--receipt', type=Path)
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--prior', type=Path, action='append', default=[])
    parser.add_argument('--cohort', default='cash_start_2026')
    parser.add_argument('--item')
    parser.add_argument('--result-ref', type=Path)
    parser.add_argument('--case', choices=('fsta', 'trend', 'fire', 'emn', 'aer'))
    parser.add_argument('--side', choices=('A', 'B'))
    parser.add_argument('--raw-contract', type=Path)
    parser.add_argument('--raw-receipt', type=Path)
    args = parser.parse_args()
    engineering_output(args.out)
    try:
        environment_identity()
    except Exception as exc:
        raise RuntimeError('Cannot identify the frozen validation environment. Use the original backtesting Python with its installed dependencies; current executable: '+sys.executable) from exc
    if args.action == 'freeze-fire-raw':
        if not args.contract:
            parser.error('freeze-fire-raw requires the original frozen case contract')
        freeze_fire_raw(args.out, args.contract)
    elif args.action in ('freeze-fsta', 'freeze-fire', 'freeze-emn', 'freeze-aer'):
        if args.action == 'freeze-aer':
            freeze_aer(args.out, cohort=args.cohort)
        else:
            options = {'item_id': args.item} if args.item else {}
            if args.result_ref:
                if args.action != 'freeze-fsta':
                    parser.error('result-ref is used only by the FSTA source resolver')
                options['result_ref'] = json.loads(args.result_ref.read_bytes())
            {'freeze-fsta': freeze_fsta, 'freeze-fire': freeze_fire, 'freeze-emn': freeze_emn}[args.action](args.out, **options)
    elif args.action == 'run-side':
        if not args.contract or not args.receipt or not args.case or not args.side:
            parser.error('run-side requires contract, receipt, case and side')
        from signal_adoption_ab import run_side
        contract = load_contract(args.contract, args.receipt)
        raw = load_fire_raw(args.contract, args.raw_contract, args.raw_receipt)
        result = run_side(args.case, contract, args.side, require_full_path=True, fire_raw=raw)
        args.out.mkdir(parents=True, exist_ok=False)
        _write_new(args.out/'result.json', {'case': args.case, 'side': args.side,
            'contract_sha256': file_hash(args.contract), 'signatures': signatures_for(result['outputs'])})
    else:
        if not args.contract or not args.receipt:
            parser.error('validation requires an explicit frozen contract and archive receipt')
        validate(args.action.removeprefix('validate-'), args.contract, args.receipt, args.out, args.prior,
                 raw_path=args.raw_contract, raw_receipt=args.raw_receipt)


if __name__ == "__main__":
    main()
