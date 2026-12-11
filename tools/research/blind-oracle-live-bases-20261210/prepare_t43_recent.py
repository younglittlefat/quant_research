"""Freeze the deployed T43 close decisions on their original grid for a fresh recent account."""
import argparse
import json
from pathlib import Path

import pandas as pd

from ops.backtest_service.form_trend_orders import freeze, run_live, standard_orders
from ops.blind_oracle.etf_orders import EngineeringInputs, MARKET
from quant_research.adapters.central import CentralStore
from quant_research_backtest_service.daily import daily_release
from quant_research_blind_oracle.adapters.market import verified
from quant_research_blind_oracle.adapters.trend_etf import TrendETF
from quant_research_signal_runtime.dynamic_etf_execution import projected_market
from quant_research_signal_runtime.trend_provider import declared_close_orders
from quant_research_signals.live import t43


def prepare(folder):
    folder.mkdir(parents=True, exist_ok=True)
    inputs = EngineeringInputs(folder)
    terms = json.loads(verified(MARKET).read_bytes())

    def read(ref):
        return json.loads(inputs.resolve(ref).read_bytes())

    symbols = t43.SYMBOLS
    calendar = TrendETF().bars(symbols, '2020-01-02', '2026-12-07')['price'].index
    sessions = calendar[calendar >= '2025-01-02'].tolist()
    assert (sessions[0], sessions[-1]) == ('2025-01-02', '2026-12-07')
    with CentralStore().connection() as con, con.cursor() as cur:
        cur.execute("SELECT trade_date,ts_code,close_price,adj_factor FROM instrument_daily "
                    "WHERE data_type='etf' AND ts_code IN (%s,%s,%s,%s,%s,%s,%s) "
                    "AND trade_date BETWEEN '20231201' AND '20261207' ORDER BY trade_date,ts_code", symbols)
        panel = pd.DataFrame(cur.fetchall(), columns=['day', 'symbol', 'price', 'factor'])
    panel['adjusted'] = panel.price.astype(float)*panel.factor.astype(float)
    prices = panel.pivot(index='day', columns='symbol', values='adjusted')
    prices.index = pd.to_datetime(prices.index)
    grid = {}
    for day in sessions[:-1]:
        if t43.formation(day, calendar)['rebalance_due']:
            grid[day] = t43.decision(day, calendar, prices.loc[:day])[0]
    freeze(folder/'targets.json', grid)
    freeze(folder/'signal-prices.json', panel[['day','symbol','price','factor']].astype(str).values.tolist())
    account = projected_market(
        inputs.resolve(terms['packet']), terms['packet'], sessions, symbols,
        {(s, d): mode for s, d, mode in read(terms['opening'])}, read(terms['splits'])['events'],
        {(x['symbol'], x['ex_date']): (x['record_date'], x['pay_date'], x['div_cash']) for x in read(terms['cash'])},
        {(x['symbol'], x['pay_date']): x for x in read(terms['payments'])},
        {(x['symbol'], x['ex_date']): x['basis'] for x in terms['post_split_cash']})
    # The deployed T43 contract uses the original sequential buy allocation.
    del account['opening_buy_allocation']
    account.update(delay=1, slippage_bps=5, initial_cash=100000)
    path = folder/'input.json'
    ref = freeze(path, dict(schema='qr-trend-orders-v1', account=account))

    def decide(day, portfolio):
        weights = grid.get(day, {})
        orders = declared_close_orders(weights, portfolio['holdings'], portfolio['total_value'],
                    lambda symbol: account['quotes'][day][symbol]['close']) if day in grid else []
        return dict(orders=orders, target_portfolio=dict(target_positions={
            symbol: dict(target_weight=w) for symbol, w in weights.items()}),
            decision_model='declared_close_target_policy', decision_date=day)

    trace = {}
    run_live(daily_release()/'qr-backtest.exe', path, ref['sha256'], decide, trace)
    orders = standard_orders(trace, sessions, 1)
    freeze(folder/'spec.json', dict(trial_id='blind-live-t43-recent-20261210',
           task_id='blind-oracle-live-bases-20261210', lane='trend_following',
           accounts=[dict(role='candidate', cohort='recent', scenario='normal', input_file=str(path.resolve()),
                          input_sha256=ref['sha256'], orders=orders)]))


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('folder', type=Path)
    prepare(parser.parse_args().folder)
