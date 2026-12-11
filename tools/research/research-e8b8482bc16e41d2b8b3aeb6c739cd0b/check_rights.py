"""Independently reconcile booked share conversions, coincident distributions and delisting exposures."""
import argparse
from collections import Counter
from decimal import Decimal, ROUND_CEILING, ROUND_FLOOR
import json
from pathlib import Path
from zipfile import ZipFile

import pandas as pd

from quant_research.adapters.central import CentralStore


def main(root):
    read=lambda p:json.loads(p.read_bytes())
    source=read(root/'split-rights/events.json')
    terms={(x['symbol'],x['first_observed_post_record_open']):x for x in source['events']}
    with ZipFile(CentralStore().resolve(source['parent_source_sha256'])) as packet:
        directory=json.loads(packet.read('directory.json'))
    delists={x['ts_code']:str(pd.Timestamp(x['delist_date']).date()) for x in directory if x.get('delist_date')}
    result={}
    for folder in sorted((root/'phase2b-service').iterdir()):
        cohort=folder.name
        receipt=read(folder/'verified.json')
        base=root/'phase2b-central'/cohort/'books/accounts'
        for account in receipt['accounts']:
            address=base/account['computation_id']
            frame=pd.read_parquet(address/'corporate_actions.parquet')
            pos=pd.read_parquet(address/'positions.parquet')
            fill=pd.read_parquet(address/'fills.parquet')
            counter=Counter()
            both=[]
            for row in frame[frame.kind.eq('split')].itertuples(index=False):
                key=row.ts_code,str(row.trade_date)
                rule=terms[key]
                exact=Decimal(str(rule['ratio']))*int(row.quantity_before)
                if rule['rounding']=='exact_integer' and exact!=int(exact):
                    raise ValueError(('fractional exact entitlement',key))
                qty=int(exact.to_integral_value(rounding=ROUND_CEILING if rule['rounding']=='ceil' else ROUND_FLOOR))
                if qty!=row.quantity_after or qty-row.quantity_before!=row.position_adjustment:
                    raise ValueError(('incorrect split adjustment',cohort,account['role'],key))
                counter['projected']+=1
                counter['entitled']+=int(row.quantity_before!=0)
                if key==('159922.SZ','2024-12-02'):
                    ex=frame[frame.ts_code.eq(key[0])&frame.trade_date.astype(str).eq(key[1])&frame.kind.eq('dividend_ex')]
                    if len(ex)!=1 or abs(ex.receivable_delta.iloc[0]-float(Decimal('0.1292')*qty))>1.e-6:
                        raise ValueError(('combined distribution differs from new-share basis',key))
                    both.append(dict(symbol=key[0],date=key[1],old_shares=int(row.quantity_before),new_shares=qty,
                                     receivable=float(ex.receivable_delta.iloc[0])))
            def at_delisting(frame):
                matches=frame[frame.ts_code.map(delists)==frame.trade_date.astype(str)]
                return sorted(set(zip(matches.ts_code,matches.trade_date.astype(str))))
            held_at=at_delisting(pos[pos.position_before.ne(0)|pos.position_after.ne(0)])
            traded_at=at_delisting(fill[fill.fill_quantity.ne(0)])
            missing=fill[fill.ts_code.eq('159657.SZ') & fill.trade_date.astype(str).between('2023-03-13','2023-03-17')]
            if missing.fill_quantity.ne(0).any():
                raise ValueError('missing-limit day has a fill')
            result['/'.join((cohort,account['role'],account['scenario']))]=dict(split_rows=counter['projected'],
                split_rows_with_entitlement=counter['entitled'],combined_159922=both,held_on_delisting=held_at,
                traded_on_delisting=traded_at,missing_limit_order_reasons=missing.reason.value_counts().to_dict())
    (root/'phase2b-diagnostics/rights-readback.json').write_text(json.dumps(result,indent=2),encoding='utf8')
    print(len(result),sum(v['split_rows_with_entitlement'] for v in result.values()),flush=True)


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('root',type=Path)
    main(cli.parse_args().root)
