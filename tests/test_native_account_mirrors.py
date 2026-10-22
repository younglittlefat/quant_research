"""A prepared NAS view never changes frozen paths or hides local corruption."""
from pathlib import Path
import shutil

from quant_research.continuity import delivery, session
from quant_research.core.experiment import canonical_hash
from test_campaign_delivery import (campaign_case, run, review_all,
                                   archive_fixture_refs, fixture_resolver)


def frozen_accounts(spec, evidence):
    hashes = {r['path']: r['sha256'] for r in evidence}
    return {role: dict(account_id=row['account_id'], manifest_sha256=hashes[str(
        Path(spec['account_root'])/'accounts'/row['account_id']/'manifest.json')])
        for role, row in spec['accounts'].items()}


def test_retained_origin_can_read_prepared_mirror_without_automatic_restore(tmp_path, monkeypatch):
    from quant_research.adapters import central
    origin = tmp_path/'origin'
    ledger, adapter, root = campaign_case(origin, monkeypatch)
    run(ledger, adapter, root); review_all(ledger)
    body, _, _ = session.load_session(ledger)
    state = ledger.status()['state']
    before = delivery.progress(body, state, origin)
    objects = tmp_path/'objects'
    archive_fixture_refs(before['evidence_refs'], objects)
    for spec in body['comparisons']:
        account_root = Path(spec['account_root'])
        account_root.rename(account_root.with_name(account_root.name+'-preserved'))
    assert origin.exists()
    fresh = tmp_path/'fresh'; fresh.mkdir()
    monkeypatch.setattr(central, 'resolve_evidence', fixture_resolver(objects))
    # Original corruption gate still prohibits an automatic restoration.
    unavailable = delivery.progress(body, state, fresh)
    assert unavailable['N'] == 0
    readback = fresh/'artifacts/research-sessions'/body['run_id']/'readback'
    assert not readback.exists()
    for spec in body['comparisons']:
        delivery.inspect_accounts(spec, frozen_refs=frozen_accounts(spec, before['evidence_refs']),
            workspace=fresh, recovery_root=readback, restore_missing_root=True)
    files = {p: p.read_bytes() for p in readback.rglob('*') if p.is_file()}
    after = delivery.progress(body, state, fresh)
    assert (after['N'], after['M'], after['R']) == (1, 1, 1)
    assert after['candidates'] == before['candidates']
    assert after['evidence_refs'] == before['evidence_refs']
    assert all(p.read_bytes() == content for p, content in files.items())
    assert origin.exists() and all(not Path(s['account_root']).exists() for s in body['comparisons'])


def test_prepared_mirror_does_not_hide_corruption_in_existing_original_root(tmp_path, monkeypatch):
    ledger, adapter, root = campaign_case(tmp_path/'origin', monkeypatch)
    run(ledger, adapter, root); review_all(ledger)
    body, _, _ = session.load_session(ledger)
    state = ledger.status()['state']
    spec = body['comparisons'][0]
    readback = delivery._account_readback_root(ledger.workspace, body['run_id'])
    mirror = readback/canonical_hash({'root': spec['account_root']})
    mirror.parent.mkdir(parents=True, exist_ok=True)
    shutil.copytree(spec['account_root'], mirror)
    table = (Path(spec['account_root'])/'accounts'/
             spec['accounts']['candidate']['account_id']/'daily_equity.parquet')
    table.write_bytes(b'preserved corruption')
    result = delivery.progress(body, state, ledger.workspace)
    assert result['N'] == 0 and result['candidates'][0]['errors']
    assert table.read_bytes() == b'preserved corruption'
