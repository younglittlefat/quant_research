"""Saved-book checks for the original split-adjusted ETF execution model.

Exact migration of the frozen split-adjusted numeric dependency;
Source, finite validation, recovery and whole-chain admission remain required.
"""
import numpy as np
import pandas as pd
from quant_research import runner
from quant_research.continuity.account_summary import account_pnl
from quant_research.core.evaluation import metrics
from quant_research.markets.etf_account import share_quantity_after

STAGE_VERSION = 1

def numeric(books, identity, adapter):
    daily=books['daily_equity'];eq=daily.set_index('trade_date')
    orders=books['order_ledger'];holds=books['holding_ledger']
    actions=books['corporate_action_ledger'];ent=books['dividend_entitlements']
    target=books['frozen_targets'].set_index('formation_date');receipt=books['formation_receipt']
    assert runner.frame_identity(target)==identity['targets'] and runner.frame_identity(receipt)==identity['formation_receipt']
    assert target.index.equals(eq.index) and pd.DatetimeIndex(receipt.formation_date).equals(eq.index)
    codes=sorted(set(holds.ts_code)|set(orders.ts_code)|set(actions.ts_code))
    def panel(frame,value,date='trade_date'):
        return frame.pivot_table(index=date,columns='ts_code',values=value,aggfunc='sum').reindex(index=eq.index,columns=codes).fillna(0.)
    hp,mv=panel(holds,'shares'),panel(holds,'market_value_cny')
    fills=panel(orders,'filled_shares');splits=actions[actions.phase.eq('split_pre_open')]
    delta=panel(splits,'shares_delta') if len(splits) else hp*0
    pd.testing.assert_frame_equal((fills+delta).cumsum(),hp,check_exact=True)
    cash,recv=float(identity['initial_cash']),0.;qty={c:0 for c in codes}
    residuals=[];witness=[]
    source_splits={s['event_id']:s for s in adapter.splits}
    dividend_sources={r.event_id:r._asdict() for r in adapter.dividends.itertuples(index=False)}
    for day,e in eq.iterrows():
        acts=actions[actions.posting_session.eq(day)]
        for s in acts[acts.phase.eq('split_pre_open')].itertuples():
            assert s.shares_before==qty.get(s.ts_code,0)
            expected=share_quantity_after(int(s.shares_before),source_splits[s.event_id],allow_decimal=True)
            assert s.shares_after==expected and s.shares_delta==expected-s.shares_before
            qty[s.ts_code]=expected
        pre_paid=float(acts[acts.phase.eq('pay_close_non_session')].entitlement_cny.sum())
        cash+=pre_paid;recv-=pre_paid
        recv+=float(acts[acts.phase.eq('ex_receivable')].entitlement_cny.sum())
        opening=cash+recv+sum(q*adapter.session['valuation_open'].at[day,c] for c,q in qty.items() if q)
        assert abs(opening-e.open_nav_cny)<1e-6 and abs(cash-e.cash_available_at_open_cny)<1e-6
        traded=0.
        for o in orders[orders.trade_date.eq(day)].itertuples():
            assert eq.index[eq.index.get_loc(o.signal_date)+identity['delay']]==day
            # Match the original ETF engine: split-adjusted inventory may yield odd requests.
            assert np.isfinite(o.requested_shares) and np.isfinite(o.filled_shares)
            assert o.requested_shares == int(o.requested_shares) and o.filled_shares == int(o.filled_shares)
            assert o.side in ('buy', 'sell') and o.requested_shares != 0
            target_shares = qty.get(o.ts_code, 0) + o.requested_shares
            assert target_shares >= 0 and target_shares % 100 == 0, 'target_holdings_not_round_lot'
            if o.side == 'buy':
                assert o.requested_shares > 0 and 0 <= o.filled_shares <= o.requested_shares
                assert o.filled_shares % 100 == 0
            else:
                assert -qty.get(o.ts_code, 0) <= o.requested_shares < 0
                assert o.filled_shares in (0, o.requested_shares)
            assert o.cost_bps==(20 if identity['cost']>1 else 5)
            notional=abs(o.filled_shares*o.execution_price)
            fee=max(notional*.0003,5.)+notional*(o.cost_bps-3)/10000 if o.filled_shares else 0.
            assert abs(fee-o.commission_cny)<1e-8
            capacity=None;adv=None
            if o.filled_shares:
                assert adapter.session['eligible'].at[day,o.ts_code] and adapter.quotes['volume'].at[day,o.ts_code]>0
                assert o.execution_price==adapter.quotes['open'].at[day,o.ts_code]==adapter.session['valuation_open'].at[day,o.ts_code]
                adv=float(adapter.adv.at[o.signal_date,o.ts_code]);capacity=notional/adv
                assert np.isfinite(capacity) and 0<=capacity<=.01
            cash-=o.filled_shares*o.execution_price+o.commission_cny
            qty[o.ts_code]=qty.get(o.ts_code,0)+o.filled_shares
            if o.side == 'sell' and o.filled_shares:
                assert qty[o.ts_code] >= 0 and qty[o.ts_code] % 100 == 0, 'post_sale_holdings_not_round_lot'
            residuals.append(abs(cash-o.cash_after));assert residuals[-1]<1e-6
            traded+=notional
            witness.append({'signal_date':str(o.signal_date.date()),'trade_date':str(day.date()),'code':o.ts_code,
                'requested':int(o.requested_shares),'filled':int(o.filled_shares),'price':o.execution_price,
                'fee_CNY':o.commission_cny,'cash_after_CNY':o.cash_after,'reason':o.reason,
                'signal_ADV20_CNY':adv,'participation':capacity})
        for r in acts[acts.phase.eq('record_close')].itertuples():
            record_qty=qty.get(r.ts_code,0)
            if r.event_id in adapter.basis:
                basis=adapter.basis[r.event_id]
                assert basis['ts_code']==r.ts_code and pd.Timestamp(basis['record_date'])==day
                record_qty=share_quantity_after(int(record_qty),basis,allow_decimal=True)
            ds=dividend_sources[r.event_id]
            assert r.entitled_shares==record_qty and r.cash_per_share==ds['cash_per_share']
            assert abs(r.entitlement_cny-record_qty*r.cash_per_share)<1e-6
        post_paid=float(acts[acts.phase.eq('pay_close')].entitlement_cny.sum());cash+=post_paid;recv-=post_paid
        assert abs(cash-e.cash_cny)<1e-6 and abs(recv-e.receivable_cny)<1e-6
        assert abs(cash+recv+mv.loc[day].sum()-e.nav_cny)<1e-6 and abs(traded/opening-e.turnover)<1e-10
        assert all(q==hp.at[day,c] for c,q in qty.items())
    for h in holds.itertuples():
        assert h.shares>0 and abs(h.market_value_cny-h.shares*adapter.session['valuation_close'].at[h.trade_date,h.ts_code])<1e-6
    pnl=account_pnl(books,initial_cash=50000)
    contributions=pnl.groupby('ts_code').pnl_contribution_cny.sum().to_dict()
    assert abs(sum(contributions.values())-(eq.nav_cny.iloc[-1]-50000))<1e-6
    fees=float(orders.commission_cny.sum());assert abs(fees-eq.commission_cny.sum())<1e-6
    weights=mv.div(eq.nav_cny,axis=0).mean().to_dict()
    months={str(m):{'PnL_CNY':float(g.nav_cny.iloc[-1]-(eq.nav_cny.shift(1).fillna(50000).loc[g.index[0]])),
        'metrics':metrics(g.daily_return),'cash_weight':float(g.cash_weight.mean()),'fees_CNY':float(g.commission_cny.sum())}
        for m,g in eq.groupby(eq.index.to_period('M'))}
    years={str(y):{'metrics':metrics(g.daily_return),'fees_CNY':float(g.commission_cny.sum()),
        'cash_weight':float(g.cash_weight.mean())} for y,g in eq.groupby(eq.index.year)}
    return {'metrics':metrics(eq.daily_return),'ending_NAV_CNY':float(eq.nav_cny.iloc[-1]),
        'PnL_CNY':float(eq.nav_cny.iloc[-1]-50000),'fees_CNY':fees,'mean_cash_weight':float(eq.cash_weight.mean()),
        'mean_asset_weights':weights,'contributions_CNY':contributions,'monthly':months,'yearly':years,
        'rows':{k:len(f) for k,f in books.items()},'descriptors':{k:runner.frame_identity(f) for k,f in books.items()},
        'order_reasons':orders.reason.value_counts().to_dict(),'filled_orders':int(orders.filled_shares.ne(0).sum()),
        'partial_fills':int((orders.filled_shares.ne(0)&orders.filled_shares.abs().lt(orders.requested_shares.abs())).sum()),
        'max_cash_residual_CNY':max(residuals,default=0.),
        'max_participation':max((w['participation'] for w in witness if w['participation'] is not None),default=None),
        'first_execution':str(orders.loc[orders.filled_shares.ne(0),'trade_date'].min()),
        'last_order':str(orders.trade_date.max()),'last_signal_in_orders':str(orders.signal_date.max()),
        'last_target':{k:float(v) for k,v in target.iloc[-1].items() if v},
        'ending_holdings':holds[holds.trade_date.eq(eq.index[-1])].to_dict('records'),
        'action_phase_counts':actions.phase.value_counts().to_dict(),
        'nonzero_rights':ent[ent.entitled_shares.ne(0)].to_dict('records'),
        'nonzero_splits':splits[splits.shares_before.ne(0)].to_dict('records') if len(splits) else [],
        'order_witnesses':witness,'daily_NAV_cash_receivable':eq.reset_index()[
            ['trade_date','nav_cny','cash_cny','receivable_cny','commission_cny','daily_return','position_count']].to_dict('records'),
        'all_raw_order_cash_open_close_NAV_quantity_price_fee_right_ADV_bridges_passed':True}
