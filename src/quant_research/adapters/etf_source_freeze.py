"""Freeze a supplier vintage and measure observable pool width, independently of accounts."""
import argparse
from collections import Counter
from decimal import Decimal, ROUND_HALF_UP
from hashlib import sha256
import json
from pathlib import Path
from zipfile import ZipFile, ZipInfo, ZIP_STORED, ZIP_DEFLATED

import numpy as np
import pandas as pd

from quant_research.adapters.central import CentralStore, artifact_file_identity
from quant_research.adapters.etf_source_capture import directory, read_pages, FIELDS
from quant_research_signals.dynamic_etf import eligibility


def band(price, multiple):
    return float((Decimal(str(price))*multiple).quantize(Decimal('.001'), rounding=ROUND_HALF_UP))


def put(packet, name, raw, compression=ZIP_DEFLATED):
    member = ZipInfo(name)  # Stable timestamp for identical frozen inputs.
    member.create_system = 0
    packet.writestr(member, raw, compression)


def build(pages, package):
    master = pages/'master.zip'
    members = directory(master)
    calendars = {p['params']['exchange']: sorted(r['cal_date'] for r in rows)
                 for p,rows in read_pages(master) if p['api']=='trade_cal'}
    if calendars['SSE'] != calendars['SZSE']:
        raise ValueError('exchange calendars differ')
    sessions = pd.Index(calendars['SSE'])
    width = pd.DataFrame(0,index=sessions,columns=['eligible','money_named','short_bond_named'])
    totals = Counter()
    inventory = {}
    missing_list, missing_delist = [], []
    with ZipFile(package, 'x', ZIP_STORED) as packet:
        for path in [master]+[pages/(m['ts_code']+'.zip') for m in members]:
            data = path.read_bytes()
            inventory[path.name] = {'sha256':sha256(data).hexdigest(),'bytes':len(data)}
            put(packet,'raw/'+path.name,data,ZIP_STORED)
        for member in members:
            code = member['ts_code']
            listing = member['list_date']
            if not listing:
                missing_list.append(code)
            if member['list_status']=='D' and not member['delist_date']:
                missing_delist.append(code)
            tables = {}
            for page, rows in read_pages(pages/(code+'.zip')):
                tables.setdefault(page['api'], []).extend(rows)
            def series(api,col):
                frame = pd.DataFrame(tables[api], columns=FIELDS[api].split(',')).set_index('trade_date')
                if frame.index.has_duplicates or not frame.index.isin(sessions).all():
                    raise ValueError(f'{api} bad dates {code}')
                return pd.to_numeric(frame[col]).reindex(sessions)
            close = series('fund_daily','close')
            volume = series('fund_daily','vol')
            amount = series('fund_daily','amount')
            factor = series('fund_adj','adj_factor')
            obs = close.notna()
            totals['bars'] += int(obs.sum())
            totals['absent_or_nonpositive_factor_on_bar'] += int((obs & ~factor.gt(0)).sum())
            # Diagnostic supplier vintage only. Historical factor revision time is unknown.
            price = (close*factor).where(close.gt(0) & factor.gt(0))
            mask, _ = eligibility(sessions, listing, member['delist_date'], volume, amount, np.log(price).diff())
            width['eligible'] += mask
            if '货币' in member['cname']:
                width['money_named'] += mask
            if any(term in member['cname'] for term in ['短债','超短债']):
                width['short_bond_named'] += mask
            up, down = series('etf_limit','up_limit'), series('etf_limit','down_limit')
            totals['missing_band_2020_on_bar'] += int((obs & (sessions>='20200101') &
                                                        ~(down.gt(0) & up.gt(down))).sum())
            previous = close.shift(1)
            scoped = previous.loc[(sessions>='20150101') & (sessions<'20200101') & previous.gt(0)]
            scoped = scoped.loc[scoped.index>=listing] if listing else scoped.iloc[:0]
            if member['delist_date']:
                scoped = scoped.loc[scoped.index<member['delist_date']]
            early = pd.DataFrame({'previous_session_close':scoped, 'up_limit':scoped.map(
                lambda x:band(x,Decimal('1.1'))), 'down_limit':scoped.map(lambda x:band(x,Decimal('.9')))})
            if len(early):
                put(packet,'proxy/'+code+'.csv',early.to_csv(index_label='trade_date',lineterminator='\n'))
            totals['early_proxy_rows'] += len(early)
            totals['dividend_provider_rows_all_dates'] += len(tables['fund_div'])
        width = width.loc[width.index>='20150101']
        annual = width.groupby(width.index.str[:4]).eligible.agg(['count','min','median','max','first','last'])
        put(packet,'width.csv',width.to_csv(index_label='trade_date',lineterminator='\n'))
        put(packet,'directory.json',json.dumps(members,ensure_ascii=False))
        metadata = dict(schema='qr-etf-source-vintage-v1', cutoff='2026-12-07',
            coverage='current provider L+D identity discovery; historical availability unverified',
            eligibility='supplier-vintage diagnostic: trailing 60 complete exchange log returns on close*adj_factor, population sigma; amount thousands CNY',
            source_versions=inventory,
            bitemporal=dict(vintage_id='page.sha256',source_ref='raw instrument ZIP / page.member',
                known_at='page.fetched_at (earliest independently witnessed version); historical publication timestamp unknown',
                valid_from=dict(fund_daily='trade_date',fund_adj='trade_date',etf_limit='trade_date',
                    fund_div='fact-specific record_date/ex_date/pay_date; announcements separate',
                    etf_basic='list_date',fund_basic='list_date',trade_cal='cal_date'),
                valid_to='daily facts valid only for that session; listing terminates before delist_date'),
            missing_list_date_excluded=missing_list,missing_delist_date_observed_trade_only=missing_delist,
            limitations=['Current provider directory cannot establish completeness of 2015 liquidations outside its database or historical classification.',
                'The 2015–2019 bands use the immediately previous session raw close +/-10%, ETF tick .001, half up. Corporate actions and exceptions may change the legal reference.',
                'No confirmed full split ledger in fund_div. fund_split probe returned 40101. Factor changes do not establish shares or cash entitlements.',
                'Daily volume does not prove opening auction availability. Individual opening halts and payment/liquidation rights require separate evidence.',
                'Retrospective vendor factor and return coverage is diagnostic. No claim that each current revision was known on the session.',
                'Fund_div original responses include dates outside the window. Apply event date and release cutoff per fact before use.'],
            totals=dict(totals), named_filter_diagnostic_max=width[['money_named','short_bond_named']].max().to_dict(),
            annual_width=json.loads(annual.to_json(orient='index')))
        put(packet,'metadata.json',json.dumps(metadata,ensure_ascii=False,indent=2))
    return metadata


def freeze(pages, package, restored):
    if package.exists():
        raise FileExistsError(package)
    package.parent.mkdir(parents=True,exist_ok=True)
    if any(package.parent.iterdir()):
        raise ValueError('bundle directory must contain only this new packet')
    metadata = build(pages, package)
    return archive_packet(package, restored, metadata)


def archive_packet(package, restored, metadata=None):
    if metadata is None:
        with ZipFile(package) as packet:
            metadata = json.loads(packet.read('metadata.json'))
    identity = artifact_file_identity(package)
    store = CentralStore()
    ref = store.freeze_tree(package.parent,expected_files={package.name:identity},io_workers=1)
    store.restore_tree(ref['sha256'],restored)
    recovered = restored/package.name
    if artifact_file_identity(recovered) != identity:
        raise ValueError('restored package mismatch')
    with ZipFile(recovered) as packet:
        if packet.testzip():
            raise ValueError('damaged recovered member')
        for name, expected in metadata['source_versions'].items():
            data = packet.read('raw/'+name)
            if len(data)!=expected['bytes'] or sha256(data).hexdigest()!=expected['sha256']:
                raise ValueError('restored original source differs')
    return dict(bundle=ref,package=identity,annual_width=metadata['annual_width'],totals=metadata['totals'],
                named_filter_diagnostic_max=metadata['named_filter_diagnostic_max'])


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ['pages','package','restored']:
        parser.add_argument(name,type=Path)
    args=parser.parse_args()
    print(json.dumps(freeze(args.pages,args.package,args.restored),indent=2))

