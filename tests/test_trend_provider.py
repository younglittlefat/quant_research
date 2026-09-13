"""Cash is an actual account and its all-zero target grid must remain numeric."""
import importlib.util
from pathlib import Path

import numpy as np
import pandas as pd
import pytest


def module(name):
    path = Path(__file__).resolve().parents[1]/'tools'/(name+'.py')
    spec = importlib.util.spec_from_file_location(name, path)
    result = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(result)
    return result


def test_cash_policy_uses_actual_engine_and_audits_zero_targets():
    bridge, engine = module('trend_provider'), module('trend_account')
    adapter = bridge.TrendAccount.__new__(bridge.TrendAccount)
    adapter.mode = 'weights'; adapter.engine = engine
    adapter.initial_cash=100000.
    adapter.sessions = pd.bdate_range('2025-01-06', periods=4)
    adapter.assets = ['A', 'PRELISTING']
    adapter.events = []
    adapter.quotes = pd.DataFrame({'trade_date': adapter.sessions, 'ts_code': 'A',
        'open': 1., 'high': 1.1, 'low': .9, 'close': 1., 'pre_close': 1., 'volume_shares': 100000.})
    adapter.quotes = pd.concat([adapter.quotes,
        adapter.quotes.iloc[[-1]].assign(ts_code='PRELISTING')], ignore_index=True)
    targets = pd.DataFrame(0., index=adapter.sessions, columns=adapter.assets)
    details = {'decisions': adapter.sessions[:-1]}
    tables, audit = adapter.replay(targets, details, cost=1., delay=2, withdrawal=False, account_id='fixture')
    assert audit['status'] == 'passed'
    assert len(tables['targets']) == 6
    assert tables['fills'].empty
    np.testing.assert_array_equal(tables['daily_account'].reported_nav, 100000.)
    np.testing.assert_array_equal(tables['daily_equity'].daily_return, 0.)
    # Tampering with one submitted target must fail even without any fill.
    changed = targets.copy(); changed.iloc[0, 0] = .1
    with pytest.raises(AssertionError):
        adapter.audit(tables, changed)
