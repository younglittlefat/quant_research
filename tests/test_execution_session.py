from copy import deepcopy
import numpy as np
import pandas as pd
import pytest

from quant_research.adapters.storage import file_hash, write_json
from quant_research.core.audit import audit_etf_account
from quant_research.core.experiment import EvidenceError
from quant_research.lanes.aer_source_preflight import load_session, quote_preflight
from quant_research.markets.etf_session import session_quotes, audit_session
from quant_research.markets.etf_account import replay_account, DIVIDEND_COLUMNS


def market():
    days = pd.bdate_range('2024-01-02', periods=5)
    quotes = {k: pd.DataFrame(10., index=days, columns=['ETF']) for k in ['open', 'close', 'pre_close', 'volume']}
    quotes['volume'] *= 10000
    targets = pd.DataFrame([.5, 0, .5, 0, 0], index=days, columns=['ETF'])
    return days, quotes, targets


def run(targets, quotes, session=None):
    return replay_account(targets, quotes, dividends=pd.DataFrame(columns=DIVIDEND_COLUMNS),
        item_id='fixture', cost_bps=5, target_event_dates=targets.index, session=session)


def policy(tmp_path, days, states, clock='scheduled_0930'):
    evidence=tmp_path/'source.txt'; evidence.write_text('fixture source', encoding='utf-8')
    refs=[{'path':str(evidence),'sha256':file_hash(evidence)}]
    rows=[{'date': str(d.date()), 'code':'ETF', 'state':s,
           'price_time':str(d.date())+('T10:30:00+08:00' if i==1 else 'T09:30:00+08:00'),
           'evidence_refs':refs} for i,(d,s) in enumerate(zip(days,states))]
    path=tmp_path/'session.json'; write_json(path, {'clock':clock,'rows':rows})
    return {'path':str(path),'sha256':file_hash(path)}


def test_delayed_first_print_not_scheduled_open_and_normal_parity(tmp_path):
    days, quotes, targets=market()
    ref=policy(tmp_path, days, ['available']*5)
    scheduled=load_session(quotes,ref,tmp_path)
    assert not scheduled['eligible'].loc[days[1],'ETF']
    result=run(targets,quotes,scheduled)
    assert result['order_ledger'].query('trade_date == @days[1]').filled_shares.eq(0).all()
    audit_session(result,scheduled)
    first=load_session(quotes,policy(tmp_path,days,['available']*5,clock='first_tradable_print'),tmp_path)
    legacy=run(targets,quotes); explicit=run(targets,quotes,first)
    for key in ['daily_equity','order_ledger','holding_ledger']:
        pd.testing.assert_frame_equal(legacy[key],explicit[key],check_exact=True)
    forged=deepcopy(legacy)
    with pytest.raises(ValueError,match='outside'): audit_session(forged,scheduled)


def test_full_suspension_values_existing_holdings_without_rewriting_volume(tmp_path):
    days, quotes, targets=market()
    quotes['close'].loc[days[2],'ETF']=np.nan
    quotes['open'].loc[days[2],'ETF']=np.nan
    quotes['pre_close'].loc[days[2],'ETF']=np.nan
    ref=policy(tmp_path,days,['available','available','full_session','available','available'],clock='first_tradable_print')
    session=load_session(quotes,ref,tmp_path)
    assert session['valuation_close'].loc[days[2],'ETF']==10
    result=run(targets,quotes,session)
    projected,_=session_quotes(quotes,session)
    audit_etf_account(result,targets,projected,initial_cash=50000)
    pd.testing.assert_frame_equal(projected['volume'],quotes['volume'])
    assert result['order_ledger'].query('trade_date == @days[2]').filled_shares.eq(0).all()
    with pytest.raises(ValueError,match='Missing held quote'): run(targets,quotes)
    assert not quote_preflight(quotes,sources={'fixture':'hash'})['quote_complete']


def test_missing_evidence_wrong_axes_and_changed_close_fail(tmp_path):
    days,quotes,targets=market(); ref=policy(tmp_path,days,['available']*5)
    session=load_session(quotes,ref,tmp_path)
    session['valuation_close'].iloc[0,0]=11
    with pytest.raises(ValueError,match='observed close'):run(targets,quotes,session)
    session=load_session(quotes,ref,tmp_path);session['eligible']=session['eligible'].iloc[1:]
    with pytest.raises(ValueError,match='axes'):run(targets,quotes,session)
    (tmp_path/'source.txt').write_text('tampered',encoding='utf-8')
    with pytest.raises(EvidenceError):load_session(quotes,ref,tmp_path)


def test_unresolved_source_stops_before_account_preflight(monkeypatch,tmp_path):
    from quant_research.continuity.execution import prepare
    monkeypatch.setattr('quant_research.continuity.execution.provider_call',lambda *a: {
        'adapter':None,'targets':None,'details':None,'sessions':None,
        'source_preflight':{'execution_inputs_ready':False,'unresolved_input_cells':109}})
    with pytest.raises(EvidenceError,match='source preflight'):prepare({}, {}, tmp_path)
