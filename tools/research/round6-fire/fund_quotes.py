"""Retain actual native fund precision; never log authentication context."""
from pathlib import Path
from datetime import datetime, timezone
import sys
import json
from quant_research.adapters.storage import write_json, file_hash

ROOT=Path(__file__).resolve().parents[3]
OUT=ROOT/'artifacts/round6-fire/native-fund-quotes'
CODES=('511010.SH','511260.SH','511270.SH','518880.SH','510500.SH','159915.SZ','159920.SZ','512880.SH')


def main():
    sys.path.insert(0,'D:/git/backtesting')
    from scripts.research.bank_fire_cashflow.fire_iter39_prepare import provider
    client=provider(); refs=[]
    for code in CODES:
        for endpoint in ('fund_daily','fund_adj'):
            path=OUT/(code+'-'+endpoint+'.json')
            if not path.exists():
                params={'ts_code':code,'start_date':'20180101','end_date':'20260918'}
                try:
                    df=getattr(client,endpoint)(**params)
                    write_json(path,{'endpoint':endpoint,'params':params,'observed_at_utc':datetime.now(timezone.utc).isoformat(),
                        'rows':len(df),'data':json.loads(df.to_json(orient='records',force_ascii=False))})
                except Exception as exc:
                    write_json(path.with_suffix('.failure.json'),{'endpoint':endpoint,'ts_code':code,
                        'error_type':type(exc).__name__,'observed_at_utc':datetime.now(timezone.utc).isoformat()})
                    raise
            body=json.loads(path.read_text(encoding='utf-8'))
            refs.append({'path':str(path),'sha256':file_hash(path),'rows':body['rows']})
            print(code,endpoint,body['rows'],flush=True)
    write_json(OUT/'receipt.json',{'refs':refs,'reason':'SQL volume integer truncation and amount2decimal differs from old native source precision; preserve original SQL evidence and capture exact same native endpoint.'})


if __name__=='__main__':main()
