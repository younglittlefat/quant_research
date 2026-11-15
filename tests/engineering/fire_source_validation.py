"""Validate a retained FIRE projection and a price-only Base source extension.

This is an evidence check, not a research runner. It neither executes accounts
nor imports the legacy project; the original independent Base oracle remains
bound by the supplied validation receipt.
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
