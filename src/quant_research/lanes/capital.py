"""Research capital defaults; explicit historical contracts retain their cash."""
import json
import math
from pathlib import Path


TREND_CAPITAL_CONFIG = Path(__file__).resolve().parents[1]/'data/trend_backtest.json'
FIRE_CAPITAL_CONFIG = Path(__file__).resolve().parents[1]/'data/fire_backtest.json'


def trend_backtest_settings():
    value=json.loads(TREND_CAPITAL_CONFIG.read_text(encoding='utf-8'))
    if value['lane']!='trend_following' or value['currency']!='CNY' or value['initial_positions']!={}:
        raise ValueError('invalid trend capital configuration')
    capital=float(value['initial_cash'])
    if not math.isfinite(capital) or capital<=0:
        raise ValueError('initial_cash must be finite and positive')
    return value


def initial_cash_for(lane, explicit=None):
    if explicit is not None:
        cash = explicit
    elif lane == 'a_share_dividend_income':
        from .dividend_income import INITIAL_CASH
        cash = INITIAL_CASH
    elif lane == 'trend_following':
        cash = trend_backtest_settings()['initial_cash']
    elif lane == 'bank_fire_cashflow':
        value = json.loads(FIRE_CAPITAL_CONFIG.read_text(encoding='utf-8'))
        if value['lane'] != lane or value['currency'] != 'CNY' or value['initial_positions'] != {}:
            raise ValueError('invalid FIRE capital configuration')
        cash = value['initial_cash']
    else:
        cash = 50000.
    cash=float(cash)
    if not math.isfinite(cash) or cash<=0:
        raise ValueError('initial_cash must be finite and positive')
    return cash
