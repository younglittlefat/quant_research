"""A cache union must not erase conflicting admitted readers or source bytes."""
import json
from pathlib import Path


def test_only_identical_overlapping_readers_share_a_lane_batch(tmp_path, monkeypatch):
    monkeypatch.syspath_prepend(str(Path(__file__).parent/'engineering'))
    import composition_batches
    monkeypatch.setattr(composition_batches, 'OUT', tmp_path)
    samples = []
    for item, lane, digest, reader in [('a', 'lane', 'first', {'format': 'parquet'}),
        ('b', 'lane', 'first', {'format': 'parquet'}),
        ('c', 'lane', 'second', {'format': 'parquet'}),
        ('d', 'lane', 'first', {'format': 'parquet', 'dates': ['date']}),
        ('e', 'other_lane', 'first', {'format': 'parquet'})]:
        path = tmp_path/'inputs'/item/'contract.json'
        path.parent.mkdir(parents=True)
        path.write_text(json.dumps({'references': {'prices': {'sha256': digest}}, 'formats': {'prices': reader}}), encoding='utf8')
        samples.append({'item_id': item, 'lane': lane})
    groups = composition_batches.admitted_groups(samples)
    assert [[s['item_id'] for s in group['samples']] for group in groups] == [['a', 'b'], ['c'], ['d'], ['e']]
