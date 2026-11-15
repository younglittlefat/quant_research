"""Validate a retained FIRE projection and a price-only Base source extension.

These source and Base-policy checks do not evaluate research candidates or
import the legacy project. Account checks reuse the public runner and its
audit/readback path; the original Base formula oracle stays independently bound.
"""
import json
from pathlib import Path
import time

import numpy as np
import pandas as pd

from quant_research.adapters.storage import Snapshot, file_hash, write_json
from quant_research.continuity.contracts import verify_ref
from quant_research_signal_runtime import fire_deployed
from quant_research_signal_runtime.provider import reference
from quant_research_signals import fire_deployed as signal


def validate_projection(parent_root, projected_root, destination):
    old, new = Snapshot(Path(parent_root)/'fire'), Snapshot(Path(projected_root)/'fire')
    before, after = [json.loads((snap.root/'market.json').read_bytes()) for snap in (old, new)]
    positions = [before['codes'].index(code) for code in after['codes']]
    count = len(before['calendar'])
    assert after['calendar'][:count] == before['calendar']
    checked = {}
    with np.load(old.root/'quotes.npz') as left, np.load(new.root/'quotes.npz') as right:
        assert set(left.files) == set(right.files)
        for field in left.files:
            expected = left[field][:, positions]
            np.testing.assert_array_equal(right[field][:count], expected, strict=True)
            checked[field] = int(expected.size)
    original_events = [row for row in before['actions'] if row['ts_code'] in after['codes']]
    assert after['actions'][:len(original_events)] == original_events
    appended = after['actions'][len(original_events):]
    assert all(pd.Timestamp(row['record_date']) > pd.Timestamp(before['calendar'][-1]) for row in appended)
    pd.testing.assert_frame_equal(old.table('base_targets.parquet'), new.table('base_targets.parquet'), check_exact=True)
    result = {'status': 'passed', 'parent_manifest_ref': reference(old.root/'manifest.json'),
              'projection_manifest_ref': reference(new.root/'manifest.json'),
              'historical_cells_exact': checked, 'historical_events_exact': len(original_events),
              'appended_events': appended, 'returns_computed': False}
    write_json(destination, result)
    return result


def extend_base(declaration, replies, destination, *, end):
    """Append observed closes, proving every previously validated target unchanged."""
    root = Path(destination)
    assert not root.exists()
    workspace = Path.cwd()
    prior = json.loads(verify_ref(declaration['source_ref'], workspace).read_bytes())
    validation = json.loads(verify_ref(declaration['validation_ref'], workspace).read_bytes())
    code = {fire_deployed.__name__: file_hash(fire_deployed.__file__), signal.__name__: file_hash(signal.__file__)}
    assert validation['status'] == 'passed' and validation['source_ref'] == declaration['source_ref']
    assert validation['code_files'] == code
    quotes = []
    for ref in replies:
        raw = json.loads(verify_ref(ref, workspace).read_bytes())
        assert raw['code'] == 0
        frame = pd.DataFrame(raw['data']['items'], columns=raw['data']['fields'])
        quotes.append(frame[['ts_code', 'trade_date', 'close']])
    quotes = pd.concat(quotes, ignore_index=True).rename(columns={'close': 'close_price'})
    assert not quotes.duplicated(['ts_code', 'trade_date']).any()
    additions, old_ends = {}, set()
    for name in ('bank_prices', 'etf_prices'):
        original = pd.read_parquet(verify_ref(prior['tables'][name]['ref'], workspace))
        last = original.trade_date.max()
        old_ends.add(last)
        selected = quotes.loc[quotes.ts_code.isin(original.ts_code)]
        overlap = selected.merge(original, on=['ts_code', 'trade_date'], suffixes=('_new', '_old'))
        assert set(overlap.ts_code) == set(original.ts_code)
        np.testing.assert_array_equal(overlap.close_price_new.to_numpy(float), overlap.close_price_old.to_numpy(float))
        additions[name] = selected.loc[selected.trade_date.gt(last), original.columns].copy()
        assert set(additions[name].trade_date) == {pd.Timestamp(end).strftime('%Y%m%d')}
    assert len(old_ends) == 1
    started = time.perf_counter()
    source = fire_deployed.retain_price_extension(declaration['source_ref'], additions,
        source_refs=replies, end=end, destination=root/'source')
    older, _ = fire_deployed.generate(declaration['source_ref'], end=pd.Timestamp(next(iter(old_ends))))
    newer, details = fire_deployed.generate(source, end=end)
    boundary = older.formation_date.max()
    pd.testing.assert_frame_equal(older.reset_index(drop=True),
        newer.loc[newer.formation_date.le(boundary)].reset_index(drop=True), check_exact=True)
    assert details['actual_target_end'] == str(pd.Timestamp(end).date())
    assert np.isfinite(newer.target_weight).all() and newer.target_weight.ge(0).all()
    assert newer.groupby('formation_date').target_weight.sum().le(1).all()
    result = {'status': 'passed', 'source_ref': source, 'code_files': code,
              'original_validation_ref': declaration['validation_ref'],
              'scope': 'Incremental actual-close extension; original independent oracle and code unchanged.',
              'old_target_rows_exact': len(older), 'new_target_rows': len(newer),
              'old_end': str(boundary.date()), 'end': end,
              'seconds': time.perf_counter()-started, 'returns_computed': False}
    write_json(root/'validation.json', result)
    return {'source_ref': source, 'validation_ref': reference(root/'validation.json')}


def validate_base_execution(providers, request, destination, *, variants):
    """Compare the public Base against the unconditional original daily policy."""
    from quant_research import runner
    from quant_research.adapters.storage import RunStore
    from quant_research.continuity.execution import prepare
    from quant_research.continuity.representative import compare_account_tables
    from quant_research.core.experiment import canonical_hash
    from quant_research.lanes.fire_reference import FIREReference
    from quant_research_signal_runtime.observation import observe_process

    root = Path(destination)
    root.mkdir(parents=True, exist_ok=True)
    store = RunStore(root)
    store.freeze('input.json', {'providers': providers, 'request': request,
                              'variants': variants, 'validator_ref': reference(__file__)})
    rows = []
    with observe_process(output=root/'observation.json') as observation:
        prepared = prepare(providers['base'], request, Path.cwd(), role='base')
        native, targets, details = (prepared[key] for key in ('adapter', 'targets', 'details'))
        assert details['mode'] == 'deployed_daily_carry'
        original = FIREReference(native.context, **request['window'])
        # Compare dispatch policies on exactly the admitted market and inputs.
        original.market = native.market
        original.sources = dict(native.sources)
        original.session = dict(native.session)
        original.account_window = dict(request['window'])
        for name, (cost, delay, withdrawal) in variants.items():
            books, refs = [], []
            for account in (original, native):
                identity = runner.account_identity(account, targets, details,
                    cost=cost, delay=delay, withdrawal=withdrawal)
                _, saved = runner.execute_account(account, store, store, canonical_hash(identity),
                    identity, targets, details, cost=cost, delay=delay, withdrawal=withdrawal)
                tables, _ = store.load_account(saved['account_id'], identity, required=True)
                books.append(tables)
                refs.append(saved)
            assert refs[0]['audit'] == refs[1]['audit']
            compared = compare_account_tables(books[1], books[0], account_id=refs[1]['account_id'],
                identity=refs[1]['identity'], reference_id=refs[0]['account_id'],
                reference_identity=refs[0]['identity'])
            rows.append({'variant': name, 'reference': refs[0], 'native': refs[1],
                         'comparison': compared, 'audit_exact': True})
            write_json(root/'progress.json', {'accounts': rows})
    assert not observation['observation_errors']
    assert observation['peak_process_tree_rss_bytes'] <= 8*1024**3
    result = {'status': 'passed', 'accounts': rows, 'observation_ref': reference(root/'observation.json'),
              'scope': 'Base execution policy regression; no candidate returns',
              'validator_ref': reference(__file__)}
    write_json(root/'validation.json', result)
    return result
