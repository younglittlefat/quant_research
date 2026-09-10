"""Read named inputs for the predeclared dividend/ROE/capital mechanisms."""
import hashlib
import json
from pathlib import Path
import pandas as pd
from common.mysql_manager import MySQLManager
from common.research_mysql_profile import apply_research_mysql_profile

ROOT = Path(__file__).resolve().parents[1]
DEST = ROOT / 'artifacts/fsta-preparation/supplements'


def main():
    apply_research_mysql_profile('local-defaults')
    manager = MySQLManager(initialize_schema=False)
    members = pd.DataFrame(manager._fetchall('SELECT ts_code,l1_name,l2_name,l3_name FROM stock_sw_industry_membership_history'))
    codes = sorted(members.loc[members.l1_name.isin(['\u94f6\u884c','\u975e\u94f6\u91d1\u878d']), 'ts_code'].unique())
    slots = ','.join(['%s']*len(codes))
    queries = {
        'daily_basic': (f'SELECT ts_code,trade_date,turnover_rate,dv_ttm,total_mv FROM stock_daily_basic WHERE ts_code IN ({slots}) AND trade_date BETWEEN %s AND %s', (*codes,'20120101','20260609')),
        'financial_indicator': (f'SELECT ts_code,ann_date,end_date,roe,assets_to_eqt FROM stock_financial_indicator WHERE ts_code IN ({slots}) AND end_date BETWEEN %s AND %s', (*codes,'20100101','20260331')),
        'raw_daily': (f"SELECT ts_code,trade_date,open_price,high_price,low_price,close_price,volume,amount,adj_factor FROM instrument_daily WHERE data_type='stock' AND ts_code IN ({slots}) AND trade_date BETWEEN %s AND %s", (*codes,'20120101','20260609')),
        'bank_index': ("SELECT ts_code,trade_date,close_price FROM instrument_daily WHERE data_type='index' AND ts_code IN ('000300.SH','000992.SH','399986.SZ') AND trade_date BETWEEN %s AND %s", ('20160101','20260609')),
        'shibor': ('SELECT trade_date,rate_3m AS shibor_3m FROM market_shibor WHERE trade_date BETWEEN %s AND %s ORDER BY trade_date', ('20120101','20260609')),
        'suspensions': (f'SELECT ts_code,trade_date,suspend_type FROM suspend_d WHERE ts_code IN ({slots}) AND trade_date BETWEEN %s AND %s', (*codes,'20120101','20260609')),
        'limits': (f'SELECT ts_code,trade_date,up_limit,down_limit FROM stk_limit WHERE ts_code IN ({slots}) AND trade_date BETWEEN %s AND %s', (*codes,'20120101','20260609')),
        'lifecycle': (f"SELECT ts_code,name,list_date,delist_date,status FROM instrument_basic WHERE data_type='stock' AND ts_code IN ({slots})", tuple(codes)),
        'balance_sheet': (f"SELECT ts_code,ann_date,f_ann_date,end_date,report_type,total_assets,total_liab FROM stock_balance_sheet WHERE ts_code IN ({slots}) AND report_type='1' AND end_date BETWEEN %s AND %s", (*codes,'20100101','20260331')),
    }
    entries = json.loads((DEST/'manifest.json').read_text(encoding='utf-8'))['entries'] if (DEST/'manifest.json').exists() else {}
    DEST.mkdir(parents=True,exist_ok=True)
    for name, (sql, params) in queries.items():
        previous = entries.get(name,{})
        path = DEST / (name+'.parquet')
        if previous.get('sql')==sql and previous.get('params')==list(params) and path.exists() and previous.get('sha256')==hashlib.sha256(path.read_bytes()).hexdigest():
            print(name,'verified preparation cache',flush=True)
            continue
        frame = pd.DataFrame(manager._fetchall(sql,params))
        if frame.empty: raise ValueError('Missing predeclared source: '+name)
        for column in frame:
            if column not in ['ts_code','trade_date','ann_date','f_ann_date','end_date','report_type','suspend_type','name','list_date','delist_date','status']:
                frame[column] = pd.to_numeric(frame[column],errors='coerce').astype(float)
            else:
                frame[column] = frame[column].astype(str)
        path = DEST / (name+'.parquet')
        frame.to_parquet(path,index=False)
        entries[name]={'file':path.name,'sha256':hashlib.sha256(path.read_bytes()).hexdigest(),'rows':len(frame),
                       'columns':list(frame),'sql':sql,'params':params,'source':'read-only local MySQL; Tushare standard endpoints',
                       'provider_calls':0,'retrieved_at':pd.Timestamp.now(tz='UTC').isoformat()}
        print(name,len(frame),frame.ts_code.nunique() if 'ts_code' in frame else 1,flush=True)
        (DEST/'manifest.json').write_text(json.dumps({'entries':entries},indent=2,default=str),encoding='utf-8')
    (DEST/'manifest.json').write_text(json.dumps({'entries':entries},indent=2,default=str),encoding='utf-8')


if __name__ == '__main__':main()
