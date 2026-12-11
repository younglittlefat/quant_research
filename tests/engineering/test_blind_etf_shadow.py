import ast
import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from quant_research_blind_oracle.adapters.aer_etf import AERETF
from quant_research_blind_oracle.sandbox import score
from quant_research_blind_oracle.schema import VaultSpec
from quant_research_signals.live import blind_etf_shadow as shadow


def test_frozen_scores_and_targets_match_original_v1():
    root = Path(__file__).resolve().parents[2]
    audit = json.loads((root/'reports/blind-oracle-r105-20261210/r105d-aer17-regime-offense/audit-export.json').read_bytes())
    specs = {'2a089478':next(t['spec'] for t in audit['trials'] if t['id']=='62b1fc04e0684ad5ae0657a2494c4205')}
    specs['2c2adbc5'] = dict(signal_code="def f(X):\n s=X['vol_scaled_return']\n return fillna(minimum(s,s-rolling_mean(s,20)),-999.0)",
        construction=dict(cash_gate='positive_score',mode='long_only',rebalance_step=20,top_k=1,volatility_target=1.,weight_cap=1.))
    adapter=AERETF();vault=VaultSpec('V1','contaminated_retest');codes=adapter.symbols(vault)
    raw=adapter.features('shadow-parity',vault,codes,b'shadow-parity')
    _,vol,_=adapter._session.last
    for definition,spec in specs.items():
        original=score(ast.parse(spec['signal_code']).body[0],raw,vol.shape)
        np.testing.assert_array_equal(shadow.scores(raw,definition),original)
        targets=adapter.target_weights('shadow-parity',vault,codes,original,spec['construction'],base_policy='broad_liquid_20')
        for day in list(targets.grid)[3::13]:
            n=vol.index.get_loc(day)+1
            actual=shadow.generate(day,definition=definition,features={k:v[:n] for k,v in raw.items()},
                                  volatility=vol.iloc[:n],sessions=vol.index[:n],identity={})
            assert actual['target_weights']==targets.grid[day]
            assert actual['metadata']['rebalance_due']


def baseline():
    return dict(as_of_date='2026-12-11',cash=50000.,holdings={},total_value=50000.,metadata={'ledger_trade_count':0})


def quote(opening=10.,close=10.,prior=10.,eligible=True):
    return dict(open=opening,close=close,pre_close=prior,eligible=eligible)


def test_buy_cash_hold_and_empty_target_exit():
    b=baseline();q={'A':quote()}
    buy=shadow.settle(b,{'A':1.},q,[],'2026-12-14')
    assert buy['holdings']['A']['shares']==4900
    assert buy['cash']==pytest.approx(975.5)
    assert buy['total_value']==pytest.approx(49975.5)
    assert b['holdings']=={}
    hold=shadow.settle(buy,None,q,[],'2026-12-15')
    assert hold['metadata']['fills']==[]
    empty=shadow.settle(hold,{},q,[],'2026-12-16')
    assert empty['holdings']=={} and empty['cash']==pytest.approx(49951.)
    assert shadow.settle(empty,{},q,[],'2026-12-16')==empty


def test_record_date_entitlement_survives_exit_until_pay_date():
    buy=shadow.settle(baseline(),{'A':1.},{'A':quote()},[],'2026-12-14')
    event=dict(ts_code='A',record_date='2026-12-14',ex_date='2026-12-15',pay_date='2026-12-17',div_cash=.2)
    sold=shadow.settle(buy,{}, {'A':quote(9.8,9.8,9.8)},[event],'2026-12-15')
    assert not sold['holdings'] and sold['metadata']['receivable_cny']==980
    before=sold['total_value']
    paid=shadow.settle(sold,None,{},[event],'2026-12-17')
    assert paid['cash']==pytest.approx(before) and paid['metadata']['receivable_cny']==0


def test_limit_halt_and_unknown_share_action():
    assert not shadow.settle(baseline(),{'A':1.},{'A':quote(11)},[],'2026-12-14')['holdings']
    assert not shadow.settle(baseline(),{'A':1.},{'A':quote(eligible=False)},[],'2026-12-14')['holdings']
    buy=shadow.settle(baseline(),{'A':1.},{'A':quote()},[],'2026-12-14')
    with pytest.raises(ValueError,match='share conversion'):
        shadow.settle(buy,None,{'A':quote(5,5,5)},[],'2026-12-15')
