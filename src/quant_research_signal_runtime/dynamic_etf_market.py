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

