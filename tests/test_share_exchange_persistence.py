"""Actual cash fixture replay -> RunStore -> exact tables and complete audits."""
import importlib.util
import json
from pathlib import Path
import sys

import pandas as pd
from pandas.testing import assert_frame_equal
import pytest

from quant_research.adapters.storage import RunStore
from quant_research.core.share_exchange_audit import audit_share_exchange
from quant_research.markets.share_exchange import ShareExchange601989

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('c104_fixture', ROOT / 'tools/research/all-lane-period-coverage-20261006/pilot-fire/c91/native_fixture_checks.py')
fx = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = fx
spec.loader.exec_module(fx)


def normalize_adapter_tables(result):
    # Same existing FIRE adapter normalization, not a relaxed comparison.
    for table in result.values():
        if not len(table.columns):
            table.columns = pd.Index([], dtype='object')


@pytest.mark.parametrize('endpoint,delay', [('floor', 1), ('ceil', 1), ('floor', 2), ('ceil', 2)])
def test_event_cash_replay_all_tables_exact_after_runstore(endpoint, delay, tmp_path):
    event = ShareExchange601989(endpoint)
    action = dict(fx.div(record='2025-09-16', ex='2025-09-17', pay='2025-09-18'),
                  ts_code=fx.NEW, event_id='successor_dividend')
    market = fx.market([action])
    rows = [('2025-09-01', fx.OLD, .261), ('2025-09-01', fx.NEW, .021),
            ('2025-09-05', fx.NEW, 0.), ('2025-09-09', fx.OLD, .1), ('2025-09-18', fx.OLD, 0.)]
    result = fx.run(market, rows, event, delay=delay, withdrawal=True, initial=1_000_000.)
    result['frozen_targets'] = fx.policy(rows).groups[pd.Timestamp('2025-09-01')].reset_index(drop=True)
    result['formation_receipt'] = pd.DataFrame({'formation_date': pd.to_datetime(['2025-09-01'])})
    normalize_adapter_tables(result)
    audit = fx.audits(result, market, event, initial=1_000_000.)
    ledger = result['share_exchange_ledger']
    assert set(ledger.phase) == {'capture', 'lock', 'locked_carry', 'release'}
    assert ledger.phase.eq('locked_carry').sum() > 1
    assert ledger.noncash_transfers.map(type).eq(str).all()
    assert result['tax_ledger'].tax_cny.sum() > 0
    assert result['orders'].fee_cny.sum() > 0
    assert result['daily_equity'].withdrawal_cny.sum() > 0
    sales = result['orders'][result['orders'].ts_code.eq(fx.NEW) & result['orders'].fill_quantity.lt(0)]
    assert sales.trade_date.lt(event.release_date).any()  # Old successor inventory is never locked.
    assert sales.trade_date.gt(event.release_date).any()  # Release lots retain odd-lot closing sale.
    store = RunStore(tmp_path / 'actual-runstore')
    identity = {'fixture': 'C104', 'endpoint': endpoint, 'delay': delay}
    store.save_account('fixture', result, identity, audit)
    loaded, _ = store.load_account('fixture', identity, required=True)
    for table in result:
        assert_frame_equal(result[table], loaded[table], check_exact=True)
    assert fx.audits(loaded, market, event, initial=1_000_000.) == audit


@pytest.mark.parametrize('event', [None, ShareExchange601989()])
def test_none_and_q0_preserve_original_economics_and_persistence(event, tmp_path):
    market = fx.market([dict(fx.div(record='2025-09-03', ex='2025-09-04', pay='2025-09-05'), ts_code=fx.NEW)])
    rows = [('2025-09-01', fx.NEW, .3), ('2025-09-18', fx.NEW, 0.)]
    result = fx.run(market, rows, event, withdrawal=True)
    original = fx.run(market, rows, use_original=True, withdrawal=True)
    for table in fx.TABLES:
        assert_frame_equal(original[table], result[table][original[table].columns], check_exact=True)
    assert ('share_exchange_ledger' in result) == (event is not None)
    if event:
        assert result['share_exchange_ledger'].empty
    normalize_adapter_tables(result)
    store = RunStore(tmp_path / 'store')
    store.save_account('q0-none', result, {'fixture': 'no-positive-event'}, fx.audits(result, market, event))
    loaded, _ = store.load_account('q0-none', required=True)
    for table in result:
        assert_frame_equal(result[table], loaded[table], check_exact=True)
    fx.audits(loaded, market, event)


@pytest.mark.parametrize('tamper', ['missing', 'extra', 'null', 'bool', 'nan', 'infinity',
                                  'value', 'duplicate', 'capture', 'carry', 'noncanonical', 'legacy_dict'])
def test_transfer_json_tampering_is_rejected(tamper):
    event = ShareExchange601989()
    market = fx.market()
    result = fx.run(market, [('2025-09-01', fx.OLD, .261)], event)
    ledger = result['share_exchange_ledger']
    index = ledger.index[ledger.phase.eq('lock')][0]
    transfer = json.loads(ledger.loc[index, 'noncash_transfers'])
    key = 'RIGHTS:' + event.event_id
    if tamper == 'missing': del transfer[event.old_code]
    if tamper == 'extra': transfer[event.new_code] = 0.
    if tamper == 'null': transfer[event.old_code] = None
    if tamper == 'bool': transfer[event.old_code] = True
    if tamper == 'nan': transfer[event.old_code] = float('nan')
    if tamper == 'infinity': transfer[event.old_code] = float('inf')
    if tamper == 'value':
        transfer[event.old_code] -= 1.; transfer[key] += 1.  # Net zero is insufficient.
    if tamper == 'capture': index = ledger.index[ledger.phase.eq('capture')][0]
    if tamper == 'carry': index = ledger.index[ledger.phase.eq('locked_carry')][0]
    value = json.dumps(transfer, sort_keys=True, separators=(',', ':'))
    if tamper == 'duplicate': value = '{"601989.SH":0,"601989.SH":0}'
    if tamper == 'noncanonical': value = json.dumps(transfer, sort_keys=True, indent=2)
    if tamper == 'legacy_dict': value = transfer
    ledger.at[index, 'noncash_transfers'] = value
    with pytest.raises(Exception, match='transfer|JSON'):
        audit_share_exchange(result, market, event)
