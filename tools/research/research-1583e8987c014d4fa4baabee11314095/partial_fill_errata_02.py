"""Append non-destructive correction to original partial-account order counts."""
from pathlib import Path
import json
import sys
ROOT=Path.cwd().resolve();RUN='research-1583e8987c014d4fa4baabee11314095'
ART=ROOT/'artifacts/research-sessions'/RUN;REPORT=ROOT/'reports'/RUN/'candidates/AER235-02'
sys.path.insert(0,str(ROOT/'tools'))
from quant_research.adapters.storage import RunStore,read_json,write_json
from quant_research.continuity import session
out=ART/'candidates/AER235-02/evaluation';rows=read_json(REPORT/'partial-native-summary.json')['rows']
store=RunStore(out/'run');fixed=[]
for row in rows:
 tables,_=store.load_account(row['account_id'],required=True)
 x=tables['order_ledger'].filled_shares
 buys=int(x.gt(0).sum());sells=int(x.lt(0).sum());total=int(x.ne(0).sum())
 assert buys==row['filled_orders'] and total==buys+sells
 fixed.append({'role':row['role'],'buy_orders':buys,'sell_orders':sells,'total_filled_orders':total,
               'manifest_ref':row['manifest_ref']})
write_json(REPORT/'partial-order-count-errata.json',{'rows':fixed,'original_review_ref':session.reference(REPORT/'review-initial-failure.md'),
 'correction':'Original partial table mislabeled positive signed filled_shares count as total trades. Buy counts remain factual; total is nonzero signed fills.'})
lines=['# AER235-02 初次部分账户成交笔数勘误','',
 '原始部分复盘表“成交笔数”误用了 `filled_shares > 0`，实际是买入笔数。下面从相同四个原生账户的 order_ledger 按有符号成交量重新计数；原表、经济复盘及收益费用账保留，不重跑。','',
 '|账户|买入笔数（原表数）|卖出笔数|总成交笔数|','|---|---:|---:|---:|']
for x in fixed:lines.append(f"|{x['role']}|{x['buy_orders']}|{x['sell_orders']}|{x['total_filled_orders']}|")
lines+=['','“总成交笔数”只统计 `filled_shares != 0`；没有把请求未成交或目标事件当成交。候选普通的买入数不能被用于解释总换手，原收费金额来自 daily_equity 的原生 commission，未改。']
(REPORT/'partial-order-count-errata.md').write_text('\n'.join(lines)+'\n',encoding='utf-8',newline='\n')
print(json.dumps(fixed,ensure_ascii=False))
