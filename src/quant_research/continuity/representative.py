"""One known account through the real delivery tail, before admitting a batch."""
from pathlib import Path
import pandas as pd

from .contracts import require
from .session import flow_identity, reference, validate_representative
from ..adapters.storage import RunStore, write_json, read_json, file_hash
from ..runner import account_identity, execute_account, frame_identity
from ..core.experiment import canonical_hash


def frozen_input_matches(frame, identity, name):
    """Only original frame or the proven wide target reset_index representation."""
    field = {'frozen_targets': 'targets', 'formation_receipt': 'formation_receipt'}[name]
    expected = identity.get(field)
    if frame_identity(frame) == expected:
        return True
    if name != 'frozen_targets' or 'formation_date' not in frame:
        return False
    dates = frame['formation_date']
    if not isinstance(pd.Index(dates), pd.DatetimeIndex) or dates.isna().any() or not dates.is_unique:
        return False
    # No casting, sorting, dropping semantic columns, resetting other indexes,
    # rounding or inferred labels. This recovers the exact bound input index.
    return frame_identity(frame.set_index('formation_date')) == expected


def compare_account_tables(current, previous, *, account_id, identity,
                           reference_id, reference_identity):
    """Map only verified account addresses; bound frozen-input item IDs stay exact."""
    require(canonical_hash(identity) == account_id and
            canonical_hash(reference_identity) == reference_id,
            'representative actual account address differs')
    require(set(current) == set(previous), 'representative table set differs')
    frozen_fields = {'frozen_targets': 'targets', 'formation_receipt': 'formation_receipt'}
    mapped = semantic = 0
    for name, frame in current.items():
        expected = previous[name]
        if name in frozen_fields:
            require(frozen_input_matches(frame, identity, name) and
                    frozen_input_matches(expected, reference_identity, name),
                    'representative frozen input identity differs')
        if 'item_id' in frame or 'item_id' in expected:
            require('item_id' in frame and 'item_id' in expected, 'identity column missing')
            if name in frozen_fields:
                # The strategy label is part of the frozen input hash and full exact frame.
                # No fallback accepts semantic labels in ordinary account ledger tables.
                semantic += 1
            else:
                require(frame.item_id.dtype == expected.item_id.dtype,
                        'account identity column dtype differs')
                require(set(frame.item_id) == {account_id} and
                        set(expected.item_id) == {reference_id},
                        'account identity column differs')
                require(len(frame) == len(expected), 'account identity row count differs')
                frame = frame.copy(); frame['item_id'] = expected.item_id.to_numpy(); mapped += 1
        pd.testing.assert_frame_equal(frame, expected, check_exact=True)
    return {'tables': len(current), 'identity_columns_mapped': mapped,
            'frozen_semantic_item_columns_exact': semantic, 'status': 'passed'}


def validate_delivery(prepare, *, root, reference_root, reference_account,
                      cost, delay, store, bindings, computation_files=None):
    """prepare returns already-admitted adapter/targets/details, or raises.

    This is a historical engineering validation, never a way to qualify a
    failed economic candidate. Interrupted reporting reuses the audited account.
    """
    root = Path(root).resolve()
    output = RunStore(root/'evidence')
    output.freeze('request.json', {'bindings': bindings, 'flow_identity': flow_identity(),
                                 'reference_account': reference_account, 'cost': cost, 'delay': delay})
    receipt_path = root/'representative.json'
    if receipt_path.exists():
        with output.timed('representative_reuse'):
            receipt = validate_representative(reference(receipt_path), root)
            require(receipt['bindings'] == bindings, 'representative bindings changed')
            return reference(receipt_path)
    with output.timed('representative_prepare'):
        prepared = prepare()
        adapter, targets, details = (prepared[k] for k in ('adapter','targets','details'))
        adapter.preflight(targets, details)
    with output.timed('representative_account'):
        identity = account_identity(adapter, targets, details, cost=cost, delay=delay, withdrawal=False,
                                    computation_files=computation_files)
        account_id = canonical_hash(identity)
        cache = RunStore(root/'accounts')
        _, account = execute_account(adapter, cache, output, account_id, identity, targets, details,
                                     cost=cost, delay=delay, withdrawal=False)
        current, account_manifest = cache.load_account(account_id, identity, required=True)
        previous, _ = RunStore(reference_root).load_account(reference_account['account_id'], reference_account['identity'], required=True)
    with output.timed('representative_comparison'):
        comparison = compare_account_tables(current, previous, account_id=account_id, identity=identity,
            reference_id=reference_account['account_id'], reference_identity=reference_account['identity'])
        output.freeze('comparison.json', comparison)
    with output.timed('representative_report'):
        output.freeze('report.json', {'scope': 'one historical account, no economic promotion',
            # Replays carry engine-only evidence that a saved-book audit cannot
            # regenerate. Retain it from the verified manifest on resume. The
            # current audit wins for every field it returns (including status),
            # so a changed/failed recheck is never hidden behind an old pass.
            'account': {**{k:v for k,v in account.items() if k not in ('reused','cache_origin')},
                        'audit': {**account_manifest['audit'], **account['audit']}},
            'dependency_receipt': prepared.get('_dependency_receipt'),
            'bindings': bindings, 'status': 'passed'})
    archive_path = root/'archive.json'
    with output.timed('representative_archive_readback'):
        # Logs stay outside the frozen payload.
        payload = root/'payload'; payload.mkdir(exist_ok=True)
        import shutil
        for name in ('request.json','comparison.json','report.json'):
            shutil.copyfile(output.root/name, payload/name)
        account_dir = payload/'accounts'/account_id
        account_dir.mkdir(parents=True, exist_ok=True)
        for source in (cache.root/'accounts'/account_id).iterdir():
            if source.is_file(): shutil.copyfile(source, account_dir/source.name)
        archive = read_json(archive_path) if archive_path.exists() else store.freeze_tree(payload)
        if not archive_path.exists(): write_json(archive_path, archive)
        restored = root/'readback'
        if not restored.exists(): store.restore_tree(archive['sha256'], restored)
        manifest = read_json(store.resolve(archive['sha256']))
        require(all(file_hash(restored/name) == item['sha256'] for name,item in manifest['files'].items()), 'representative readback incomplete')
    evidence = {'prepare': output.root/'request.json', 'replay': cache.root/'accounts'/account_id/'manifest.json',
                'audit': cache.root/'accounts'/account_id/'manifest.json', 'comparison': output.root/'comparison.json',
                'report': output.root/'report.json', 'archive': archive_path, 'readback': restored/'report.json'}
    receipt = {'flow_identity': flow_identity(), 'bindings': bindings,
               'adapter_engine': type(adapter).__name__, 'initial_cash': adapter.initial_cash,
               'steps': {name: {'status': 'passed','evidence_refs':[reference(path)]} for name,path in evidence.items()},
               'account_refs': [{**account, 'root': str(cache.root)}]}
    write_json(receipt_path, receipt)
    validate_representative(reference(receipt_path), root)
    return reference(receipt_path)
