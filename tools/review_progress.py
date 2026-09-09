from pathlib import Path
import json
root=Path(__file__).resolve().parents[1]/'artifacts/runs/initial-v1'
for lane in ['adaptive_etf_rotation','trend_following','bank_fire_cashflow','equity_market_neutral']:
    files=sorted((root/lane/'items').glob('*/result.json'))
    print(lane,len(files))
    for path in files:
        r=json.loads(path.read_text(encoding='utf-8'));p=r['comparison'];c=p['candidate']
        print(r['item_id'],*[round(x*100,2) for x in [c['annual_return'],p['control']['annual_return'],p['annual_return_gap'],c['max_drawdown'],p['drawdown_increment']]],round(r['inference']['one_sided_p'],3))
