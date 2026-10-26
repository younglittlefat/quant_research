"""Unadopted FIRE saved-book reader; numerical functions are spec dependencies.

The caller must still perform the complete original M/N, source, period,
performance and publication chains. This draft grants no production admission.
"""
import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd

STAGE_VERSION = 1


def inspect_saved_account(ctx, q):
    """Read one original account and its archived bytes without a replay."""
    from quant_research.adapters.storage import RunStore
    from quant_research.continuity.contracts import verify_ref
    from quant_research.continuity.cell_pipeline import reference
    from quant_research.core.experiment import canonical_hash

    assert q['author'] == '/root' and q['financial_replays'] == 0
    numeric = ctx.module('numeric')
    checked = lambda reference: verify_ref(reference, ctx.workspace)
    read = lambda reference: json.loads(checked(reference).read_bytes())
    identity, aid = q['identity'], q['account_id']
    assert canonical_hash(identity) == aid
    assert identity['initial_cash'] == 1000000.0
    assert identity['account_window'] == q['window']
    assert identity['execution_units'] == 'a_share_board_v1'
    assert (identity['cost'], identity['delay'], identity['withdrawal']) == tuple(q['account_job'][2:])
    campaign = read(q['campaign_result_ref'])
    accounts = {**campaign['accounts'], **campaign['base_accounts']}
    original = accounts[q['role']]
    assert original['account_id'] == aid and original['identity'] == identity
    manifest_path = checked(q['manifest_ref'])
    root = Path(q['account_root']).resolve(strict=True)
    assert manifest_path.resolve() == root/'accounts'/aid/'manifest.json'
    assert original['manifest_sha256'] == q['manifest_ref']['sha256']

    # Calling the original reader as an unbound method avoids RunStore's
    # directory-creating constructor on an input or production path.
    class OriginalReadOnlyAccount:
        def __init__(self, base):
            self.root = base
        def verify_account_files(self, account_id, expected):
            return RunStore.verify_account_files(self, account_id, expected)
    source = OriginalReadOnlyAccount(root)
    books, manifest = RunStore.load_account(source, aid, identity, required=True)
    assert manifest == read(q['manifest_ref']) and manifest['identity'] == identity
    audit = manifest['audit']
    assert audit['status'] == audit['sources']['status'] == audit['share_exchange']['status'] == 'passed'
    if identity.get('implementation_check'):
        assert audit['implementation']['status'] == 'passed'
    required = {'daily_equity', 'positions', 'orders', 'accounting', 'targets',
                'frozen_targets', 'formation_receipt', 'corporate_actions',
                'tax_ledger', 'share_exchange_ledger'}
    assert set(books) == required

    archive = read(q['archive_ref'])
    assert archive['status'] == 'passed'
    readback = Path(archive['readback'])/'campaign/_accounts/accounts'/aid
    assert Path(q['readback_account_root']).resolve(strict=True) == readback.resolve(strict=True)
    assert hashlib.sha256((readback/'manifest.json').read_bytes()).hexdigest() == q['manifest_ref']['sha256']
    tablemap, readbacks = [], []
    for name, descriptor in manifest['tables'].items():
        actual, restored = manifest_path.parent/descriptor['file'], readback/descriptor['file']
        original_bytes, restored_bytes = actual.read_bytes(), restored.read_bytes()
        assert original_bytes == restored_bytes
        assert hashlib.sha256(original_bytes).hexdigest() == descriptor['sha256']
        frame = books[name]
        assert len(frame) == descriptor['rows'] and list(frame) == descriptor['columns']
        tablemap.append(dict(role=q['role'], account_id=aid, table=name,
            rows=len(frame), columns=list(frame), actual_raw_ref=reference(actual), readback_ref=reference(restored),
            ordered_frame_sha256=hashlib.sha256(pd.util.hash_pandas_object(frame,index=True).values.tobytes()).hexdigest()))
        readbacks.append(dict(role=q['role'], table=name, original_ref=reference(actual), readback_ref=reference(restored), SHA_bytes_equal=True))
    market_manifest = read(q['market_manifest_ref'])
    marketroot = checked(q['market_manifest_ref']).parent
    files = {key:checked(dict(path=str(marketroot/value['file']), sha256=value['sha256']))
             for key,value in market_manifest['entries'].items()}
    checked(market_manifest['protocol_ref'])
    market = json.loads(files['market.json'].read_bytes())
    exchange = read(q['share_exchange_ref'])
    for key in ('protocol_ref', 'source_ref', 'market_admission_ref'):
        checked(exchange[key])
    market['_saved_exchange_definition'] = exchange['event']
    assert identity['sources']['fire'] == canonical_hash(market_manifest)
    calendar = pd.DatetimeIndex(market['calendar'])
    sessions = calendar[(calendar >= q['window']['start']) & (calendar <= q['window']['end'])].strftime('%Y-%m-%d').tolist()
    assert sessions == q['sessions'] and sessions[0] == q['window']['start'] and sessions[-1] == q['window']['end']
    eq, accounting, positions = books['daily_equity'], books['accounting'], books['positions']
    assert accounting.iloc[0].cash_before == 1000000.0
    assert positions.loc[positions.trade_date.eq(eq.trade_date.iloc[0]), 'position_before'].eq(0).all()
    with np.load(files['quotes.npz'], allow_pickle=False) as arrays:
        quotes = {key:arrays[key] for key in ('open','adv20','volume','close','up_limit','down_limit')}
        numbers = numeric.account_numbers(books, identity, sessions, market, quotes)
        numbers['machine_FIFO_tax_read'] = numeric.fifo_tax(books, market)
    return dict(numbers=numeric.clean(numbers), tablemap=tablemap, readbacks=readbacks,
                financial_replays=0, production_admitted=False)
