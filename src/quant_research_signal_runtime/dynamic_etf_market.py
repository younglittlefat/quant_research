"""Load a pinned whole-market supplier vintage and project execution-only subsets."""
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
from zipfile import ZipFile

import numpy as np
import pandas as pd

from quant_research.adapters.etf_source_capture import directory, read_pages, FIELDS
from quant_research_signals.dynamic_etf import eligibility


def passive_market(path, reference):
    """Measure historical passive targets in this supplier vintage; no account calculation."""
    raw = Path(path).read_bytes()
    if len(raw) != reference['bytes'] or sha256(raw).hexdigest() != reference['sha256']:
        raise ValueError('whole-market source differs')
    with ZipFile(BytesIO(raw)) as packet:
        metadata = json.loads(packet.read('metadata.json'))
        def member(name):
            data = packet.read('raw/'+name)
            ref = metadata['source_versions'][name]
            if len(data)!=ref['bytes'] or sha256(data).hexdigest()!=ref['sha256']:
                raise ValueError('source member differs')
            return BytesIO(data)
        master = member('master.zip')
        identities = directory(master)
        calendar = sorted(r['cal_date'] for p,rows in read_pages(master)
                          if p['api']=='trade_cal' and p['params']['exchange']=='SSE' for r in rows)
        sessions = pd.Index(calendar)
        observed = {}
        for record in identities:
            code = record['ts_code']
            rows = {'fund_daily':[], 'fund_adj':[]}
            for page, values in read_pages(member(code+'.zip')):
                if page['api'] in rows:
                    rows[page['api']].extend(values)
            daily, factors = (pd.DataFrame(rows[api],columns=FIELDS[api].split(',')).set_index('trade_date')
                              .reindex(sessions) for api in ('fund_daily','fund_adj'))
            price = (daily.close* factors.adj_factor).astype(float)
            mask, amount = eligibility(sessions,record['list_date'],record['delist_date'],daily.vol,
                                       daily.amount.astype(float),np.log(price.where(price>0)).diff())
            observed[code] = amount.where(mask)
    result = pd.DataFrame(observed)
    result.index = pd.to_datetime(result.index,format='%Y%m%d')
    return result


def project_execution(account, involved):
    """Retain all rows of involved positions throughout the window, and all action receipts."""
    keep = set(involved) | {event['symbol'] for event in account['corporate_actions']}
    quotes = {day: {symbol:q for symbol,q in rows.items() if symbol in keep}
              for day,rows in account['quotes'].items()}
    # The observed-open protocol needs a market session even for a flat account.
    for day in quotes:
        if not quotes[day]:
            quotes[day] = account['quotes'][day]
    return dict(account,quotes=quotes)


def execution_assets(targets_by_role, starting_positions=()):
    """Union for execution after full-market formation. Include carried positions."""
    selected = set(starting_positions)
    for frame in targets_by_role.values():
        if not frame.columns.is_unique:
            raise ValueError('duplicate target column')
        selected.update(frame.columns[frame.gt(0).any(axis=0)])
    return selected


def pending_disposition_quote(last_close):
    """Carry an unliquidated mark after a documented halt or termination; block all fills."""
    if not np.isfinite(last_close) or last_close<=0:
        raise ValueError('no defensible last mark')
    return dict(open=last_close,close=last_close,high=last_close,low=last_close,pre_close=last_close,
                volume=0,up_limit=None,down_limit=None,observed_open=None,opening_halt=True,
                full_session_halt=True,valuation_only=True)


def adjudicated_dividends(symbol, rows, dates, cash_decisions, payment_terms):
    """Select one economic distribution using published terms for ambiguous payments."""
    dividends = {}
    payments = {}
    for row in rows:
        ex = row['ex_date']
        if row['div_proc'] != '实施' or ex not in dates:
            continue
        record, pay, cash = row['record_date'], row['pay_date'], row['div_cash']
        terms = payment_terms.get((symbol, pay))
        if terms is not None:
            if ex != terms['ex_date'] or cash != terms['cash_per_share']:
                continue
            record = terms['record_date']
        fields = (record, pay, cash)
        decision = cash_decisions.get((symbol, ex))
        if decision is not None and decision != fields:
            continue
        if row['imp_anndate'] > ex or dividends.setdefault(ex, fields) != fields:
            raise ValueError(f'unresolved distribution {symbol} {ex}')
        if payments.setdefault((record, pay, cash), ex) != ex:
            raise ValueError(f'conflicting ex dates for one distribution {symbol} {pay}')
    return dividends


def trend_market(path, reference, share_events, cash_decisions, post_split_cash, *, payment_terms=None,
                 prefix_dates=None):
    """Build session-close signal panels from raw quotes and adjudicated entitlements.

    Lifecycle dates refer to the supplied directory vintage. Calling this loader
    does not certify that the provider delivered that vintage on historical dates.
    """
    raw = Path(path).read_bytes()
    if len(raw)!=reference['bytes'] or sha256(raw).hexdigest()!=reference['sha256']:
        raise ValueError('whole-market source differs')
    splits = {}
    for event in share_events:
        key = event['symbol'], event['first_observed_post_record_open'].replace('-','')
        if key in splits or event['record_date']>=event['first_observed_post_record_open']:
            raise ValueError('ambiguous unit change')
        splits[key] = float(event['ratio'])
    with ZipFile(BytesIO(raw)) as packet:
        metadata = json.loads(packet.read('metadata.json'))
        def member(name):
            data = packet.read('raw/'+name)
            pin = metadata['source_versions'][name]
            if len(data)!=pin['bytes'] or sha256(data).hexdigest()!=pin['sha256']:
                raise ValueError('source member differs')
            return BytesIO(data)
        master = member('master.zip')
        identities = directory(master)
        dates = pd.Index(sorted(r['cal_date'] for p,rows in read_pages(master) if
                        p['api']=='trade_cal' and p['params']['exchange']=='SSE' for r in rows))
        prefix_indices = [] if prefix_dates is None else dates.get_indexer(
            pd.DatetimeIndex(prefix_dates(pd.to_datetime(dates))).strftime('%Y%m%d'))
        if any(i < 60 for i in prefix_indices):
            raise ValueError('prefix date lacks market history')
        columns = {k:{} for k in ('price','open','close','amount','eligible','liquidity')}
        for row in identities:
            symbol = row['ts_code']
            bars, cash_rows = [], []
            for page,rows in read_pages(member(symbol+'.zip')):
                if page['api']=='fund_daily':
                    bars.extend(rows)
                if page['api']=='fund_div':
                    cash_rows.extend(rows)
            dividends = adjudicated_dividends(symbol, cash_rows, dates, cash_decisions, payment_terms or {})
            bars = pd.DataFrame(bars,columns=['trade_date','open','close','amount','vol'])
            bars = bars.set_index('trade_date').reindex(dates).astype(float)
            close = bars.close.where(bars.close>0)
            adjustment = pd.Series(1.,index=dates)
            for (asset,day),ratio in splits.items():
                if asset==symbol:
                    adjustment.at[day] = ratio
            for ex,(_,_,cash) in dividends.items():
                ratio = adjustment.at[ex]
                if ratio!=1 and (symbol,ex) not in post_split_cash:
                    raise ValueError(f'missing dividend share basis {symbol} {ex}')
                # Reinvest the ex-date cash at the first available ex-rights close.
                marks = close.loc[ex:].dropna()
                if marks.empty:
                    # There is no subsequent observed signal price to adjust.
                    # The funded account still settles its own record-date rights.
                    continue
                first = marks.index[0]
                if first!=ex and (adjustment.loc[ex:first]!=1).any():
                    raise ValueError(f'unresolved split during unpriced distribution {symbol} {ex}')
                adjustment.at[first] += ratio*cash/marks.iloc[0]
            price = close*adjustment.cumprod()
            eligible,liquidity = eligibility(dates,row['list_date'],row['delist_date'],bars.vol,
                                            bars.amount,np.log(price/price.shift()))
            if len(prefix_indices):
                log_returns = np.log(price/price.shift()).to_numpy()
                amounts = bars.amount.to_numpy()
                volumes = bars.vol.to_numpy()
                mature = dates.searchsorted(row['list_date'])+62 if row['list_date'] else len(dates)
                for i in prefix_indices:
                    median = np.median(amounts[i-19:i+1])
                    active = (i >= mature and (not row['delist_date'] or dates[i] < row['delist_date'])
                              and volumes[i]>0 and median>=10000 and log_returns[i-59:i+1].std()>=.003)
                    if bool(eligible.iloc[i]) != bool(active) or (active and liquidity.iloc[i]!=median):
                        raise ValueError(f'prefix membership differs for {symbol} on {dates[i]}')
            for name,values in zip(columns,(price,bars.open,close,bars.amount,eligible,liquidity.where(eligible))):
                columns[name][symbol] = values
    frames = {name:pd.DataFrame(values) for name,values in columns.items()}
    for frame in frames.values():
        frame.index = pd.to_datetime(frame.index)
    return frames

