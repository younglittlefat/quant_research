"""Frozen cash-account quantity conventions; opt-in STAR-board support.

SSE STAR FAQ (2019), https://edu.sse.com.cn/tib/qa/c/4761956.shtml:
buy/sell declarations start at 200 shares and then increase by one share;
an entire selling balance below 200 may be sold.  The 50,000-share market
declaration ceiling is used conservatively by this next-open research model.
The legacy convention remains the default for frozen historical accounts.
"""
import math


LEGACY = 'round_lot_100'
BOARD = 'a_share_board_v1'


def units(code, model=LEGACY):
    if model not in (LEGACY, BOARD):
        raise ValueError('Unknown cash-account execution units: '+str(model))
    if model == BOARD and str(code).endswith('.SH') and str(code).startswith(('688', '689')):
        return 200, 1, 50_000
    return 100, 100, None


def target_quantity(shares, code, model=LEGACY):
    minimum, step, _ = units(code, model)
    quantity = max(0, math.floor(shares/step)*step)
    return quantity if quantity >= minimum else 0


def buy_quantity(shares, code, model=LEGACY):
    minimum, step, maximum = units(code, model)
    quantity = max(0, math.floor(shares/step)*step)
    if maximum is not None:
        quantity = min(quantity, maximum)
    return quantity if quantity >= minimum else 0


def sale_quantity(shares, available, code, model=LEGACY):
    minimum, step, maximum = units(code, model)
    quantity = max(0, min(int(shares), int(available)))
    if maximum is not None:
        quantity = min(quantity, maximum)
    if quantity >= available:
        return quantity
    quantity = quantity//step*step
    return quantity if quantity >= minimum else 0


def valid_buy(quantity, code, model=LEGACY):
    return quantity == int(quantity) and quantity > 0 and buy_quantity(quantity, code, model) == quantity
