"""Research capital defaults; explicit historical contracts retain their cash."""
import json
import math
from pathlib import Path


TREND_CAPITAL_CONFIG = Path(__file__).resolve().parents[1]/'data/trend_backtest.json'


def trend_backtest_settings():
    value=json.loads(TREND_CAPITAL_CONFIG.read_text(encoding='utf-8'))
    if value['lane']!='trend_following' or value['currency']!='CNY' or value['initial_positions']!={}:
        raise ValueError('invalid trend capital configuration')
    capital=float(value['initial_cash'])
    if not math.isfinite(capital) or capital<=0:
        raise ValueError('initial_cash must be finite and positive')
    return value


def initial_cash_for(lane, explicit=None):
    cash=explicit if explicit is not None else (trend_backtest_settings()['initial_cash'] if lane=='trend_following' else 50000.)
    cash=float(cash)
    if not math.isfinite(cash) or cash<=0:
        raise ValueError('initial_cash must be finite and positive')
    return cash
