"""Small hand-computable funded option cases; no research returns."""
from pathlib import Path
from types import SimpleNamespace
import argparse
import json

import pandas as pd

from trend_early_definitions import file_ref
from trend_option_cash import OptionCashBook,OptionAccountBlocked


def setup(cash=6000.,cost=1.):
    dates=pd.bdate_range('2020-01-01',periods=40)
    rows=[]
    for day in dates:
        for code,price,strike,kind in [('LONG',.05,4.,'P'),('SHORT',.01,3.5,'P'),('CALL',.01,4.5,'C')]:
            rows.append(dict(trade_date=day,ts_code=code,close=price,settle=price,vol=100.,per_unit=10000.,
                exercise_price=strike,call_put=kind,maturity_date=dates[35],source_admitted=True,opening_margin=2400.))
    frame=pd.DataFrame(rows);shared=SimpleNamespace(cash=cash,units={})
    book=OptionCashBook(shared,frame,cost=cost)
    def leg(code,side,tranche='single'):return SimpleNamespace(ts_code=code,side=side,tranche=tranche)
    return dates,frame,book,shared,leg


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--out',required=True);args=parser.parse_args()
    root=Path(args.out);assert not root.exists();root.mkdir(parents=True);checks=[]
    for cost in [1.,2.]:
        dates,frame,book,shared,leg=setup(1000.,cost)
        assert book.roll(dates[1],dates[0],[leg('LONG',1)],'I11-B01',100000.,4.)
        assert book.positions=={'LONG':1}
        expected=1000-500-5-500*.005*cost
        assert abs(shared.cash-expected)<1e-9 and book.mark(dates[1],persist=True)==500
        assert book.attempts[0]['requested_quantity']==2 and book.attempts[0]['filled_quantity']==1
        assert book.roll(dates[2],dates[1],[],'I11-B01',100000.,4.)
        assert not book.positions and abs(shared.cash-(1000-2*(5+500*.005*cost)))<1e-9
        checks.append(dict(case=f'one_actual_long_cash_and_roundtrip_cost_{cost}',passed=True))
    dates,frame,book,shared,leg=setup(500.)
    book.roll(dates[1],dates[0],[leg('LONG',1)],'I11-B01',100000.,4.)
    assert not book.positions and shared.cash==500 and book.attempts[0]['reason']=='remaining_cash_limited'
    checks.append(dict(case='premium_without_fee_is_insufficient',passed=True))
    dates,frame,book,shared,leg=setup(2000.)
    book.roll(dates[1],dates[0],[leg('LONG',1),leg('SHORT',-1)],'I11-B02',100000.,4.)
    assert not book.positions and shared.cash==2000
    checks.append(dict(case='net_debit_cash_does_not_replace_initial_short_margin',passed=True))
    dates,frame,book,shared,leg=setup(6000.)
    book.roll(dates[1],dates[0],[leg('LONG',1),leg('SHORT',-1)],'I11-B02',100000.,4.)
    assert book.positions=={'LONG':2,'SHORT':-2}
    assert abs(shared.cash-(6000-800-20-1200*.005))<1e-9
    assert len(book.margin_events)==1 and book.margin_events[0]['temporarily_required_margin']==4800
    assert [r['ts_code'] for r in book.fills]==['LONG','SHORT']
    shared.cash=2000.
    assert not book.roll(dates[2],dates[1],[],'I11-B02',100000.,4.) and len(book.positions)==2
    assert book.attempts[-1]['reason']=='remaining_cash_cannot_release_combination'
    shared.cash=6000.
    assert book.roll(dates[3],dates[2],[],'I11-B02',100000.,4.) and not book.positions
    assert abs(shared.cash-(6000+800-20-1200*.005))<1e-9
    checks.append(dict(case='put_spread_cash_margin_construct_and_release',passed=True))
    dates,frame,book,shared,leg=setup(6000.)
    book.quotes.loc[(dates[1],'SHORT'),'per_unit']=10132.
    book.roll(dates[1],dates[0],[leg('LONG',1),leg('SHORT',-1)],'I11-B02',100000.,4.)
    assert not book.positions and book.attempts[0]['reason']=='not_same_unit_protected_debit_structure'
    checks.append(dict(case='different_multiplier_legs_do_not_form_protected_spread',passed=True))
    dates,frame,book,shared,leg=setup(6000.)
    book.roll(dates[1],dates[0],[leg('LONG',1),leg('CALL',-1)],'I11-B04',1000000.,4.)
    assert not book.positions and book.attempts[0]['requested_quantity']>0
    assert book.attempts[0]['reason']=='no_call_underlying_for_original_no_naked_short_policy'
    checks.append(dict(case='long_put_does_not_cover_short_call',passed=True))
    dates,frame,book,shared,leg=setup(6000.)
    book.quotes.loc[(dates[1],'LONG'),'vol']=0.
    assert not book.roll(dates[1],dates[0],[leg('LONG',1)],'I11-B01',100000.,4.) and not book.positions
    checks.append(dict(case='no_close_volume_no_fill',passed=True))
    dates,frame,book,shared,leg=setup(6000.)
    book.quotes.loc[(dates[1],'LONG'),'vol']=1.
    book.roll(dates[1],dates[0],[leg('LONG',1)],'I11-B01',100000.,4.)
    assert book.positions=={'LONG':1} and book.attempts[0]['reason']=='daily_contract_volume_limited'
    checks.append(dict(case='quantity_cannot_exceed_daily_contract_volume',passed=True))
    dates,frame,book,shared,leg=setup(6000.)
    book.roll(dates[1],dates[0],[leg('LONG',1)],'I11-B01',100000.,4.)
    assert book.positions=={'LONG':2};book.quotes.loc[(dates[2],'LONG'),'vol']=1.
    assert not book.roll(dates[2],dates[1],[],'I11-B01',100000.,4.) and book.positions=={'LONG':2}
    assert book.attempts[-1]['reason']=='held_structure_exceeds_daily_volume'
    checks.append(dict(case='close_structure_cannot_exceed_daily_contract_volume',passed=True))
    dates,frame,book,shared,leg=setup(6000.)
    book.roll(dates[1],dates[0],[leg('LONG',1)],'I11-B01',100000.,4.);book.mark(dates[1],persist=True)
    book.quotes.loc[(dates[2],'LONG'),['per_unit','exercise_price','close']]=[10132.,3.948,.051]
    value=book.mark(dates[2],persist=True)
    assert abs(value-2*10132*.051)<1e-9 and book.term_changes[0]['old_multiplier']==10000
    assert book.positions=={'LONG':2}
    checks.append(dict(case='dated_multiplier_adjusts_market_value_not_contract_count',passed=True))
    dates,frame,book,shared,leg=setup(6000.)
    book.roll(dates[1],dates[0],[leg('LONG',1)],'I11-B01',100000.,4.)
    book.quotes.loc[(dates[2],'LONG'),'close']=float('nan')
    assert book.mark(dates[2],persist=True)==1000 and book.position_rows[-1]['valuation_field']=='settle'
    assert not book.roll(dates[2],dates[1],[],'I11-B01',100000.,4.)
    book.quotes.loc[(dates[2],'LONG'),'settle']=float('nan')
    blocked=False
    try:book.mark(dates[2])
    except OptionAccountBlocked:blocked=True
    assert blocked
    checks.append(dict(case='settlement_valuation_does_not_enable_stale_close_fill',passed=True))
    dates,frame,book,shared,leg=setup(6000.)
    book.roll(dates[1],dates[0],[leg('LONG',1),leg('SHORT',-1)],'I11-B02',100000.,4.)
    blocked=False
    try:book.mark(dates[33],persist=True)
    except OptionAccountBlocked:blocked=True
    assert blocked
    checks.append(dict(case='unreleased_combination_blocks_at_automatic_release',passed=True))
    import trend_option_cash
    result=dict(schema='trend_option_cash_fixture.v1',checks=checks,passed=len(checks),source='synthetic only',
        code_refs=[file_ref(__file__),file_ref(trend_option_cash.__file__)],candidate_accounts_executed=0,
        boundary='Cash component checks only; mixed ETF integration, persisted independent audit, source admission and actual research remain pending.')
    (root/'fixture.json').write_text(json.dumps(result,ensure_ascii=False,sort_keys=True,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(dict(passed=len(checks),candidate_accounts_executed=0)),flush=True)


if __name__=='__main__':main()
