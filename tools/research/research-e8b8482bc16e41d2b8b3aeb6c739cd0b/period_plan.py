"""Register the R89 market calendar's observation horizon on the original research task."""
import argparse
from datetime import datetime, timezone
from io import BytesIO
import json
from pathlib import Path
from zipfile import ZipFile

import pandas as pd

from quant_research.adapters.central import CentralStore
from quant_research.adapters.etf_source_capture import read_pages
from quant_research.adapters.storage import RunStore
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity.session import record_period_plan, reference


def register(root):
    folder = root/'phase2b-period'
    evidence = RunStore(folder)
    protocol = json.loads((root/'protocol-freeze.json').read_bytes())
    with ZipFile(CentralStore().resolve(protocol['source_sha256'])) as packet:
        pages = [(p,rows) for p,rows in read_pages(BytesIO(packet.read('raw/master.zip')))
                 if p['api']=='trade_cal' and p['params']['exchange']=='SSE']
    (page,opening_sessions), = pages
    observed = pd.Timestamp(page['fetched_at']).tz_convert('Asia/Shanghai')
    raw = json.loads((folder/'official-all-days.json').read_bytes())
    assert raw['code']==0
    data = [dict(zip(raw['data']['fields'],r)) for r in raw['data']['items']]
    rows = sorted([dict(date=str(pd.Timestamp(r['cal_date']).date()),is_open=bool(r['is_open'])) for r in data],
                  key=lambda r:r['date'])
    sessions = [r['date'] for r in rows if r['is_open'] and (r['date'] < str(observed.date()) or observed.hour>=16)]
    source = sorted(str(pd.Timestamp(r['cal_date']).date()) for r in opening_sessions if r['cal_date']>='20200101')
    if sessions != source or sessions[-1]!='2026-12-07':
        raise ValueError('original market calendar differs from official all-days coverage')
    evidence.freeze('calendar.json',dict(schema='trading_calendar_v1',api_name='trade_cal',
                    source_ref=reference(folder/'official-all-days.json'), rows=rows,
                    retrieved_at=json.loads((folder/'observer.json').read_bytes())['retrieved_at']))
    regimes = [dict(id=f'calendar_year_{y}',start=f'{y}-01-01',end=min(f'{y}-12-31',sessions[-1]),
                    reason='Calendar-year partition retained from trend R88; final year ends at R89 cutoff.')
               for y in range(2020,2027)]
    path = folder/'period-plan.json'
    if not path.exists():
        evidence.freeze(path.name,dict(schema='period_coverage_plan_v1',lane='trend_following',
                        as_of=observed.isoformat(), source_calendar_page=page['sha256'],
                        recorded_at=datetime.now(timezone.utc).isoformat(),source_as_of_basis=
                        'Timestamp of original frozen SSE trading-calendar response. The all-days confirmation and this registration are later.',
                        cutoff=sessions[-1], calendar_ref=reference(folder/'calendar.json'),
                        data_admission_refs=[reference(root/'protocol-freeze.json'),reference(root/'phase2b-studies/studies.json')],
                        exposure_note='Previously observed development history, original A7 retained.',
                        regimes=regimes,strategy_ids=protocol['candidate_ids']))
    ledger = MySQLResearchLedger('trend_following',workspace=Path.cwd())
    response = record_period_plan(ledger,plan_ref=reference(path))
    evidence.freeze('central-period.json',response)
    print(response)


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('root',type=Path)
    register(cli.parse_args().root)
