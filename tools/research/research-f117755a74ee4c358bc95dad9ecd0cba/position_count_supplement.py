"""Original quantity slots versus positive marked-value slots; linked operational clarification."""
import ast
from pathlib import Path
import pandas as pd
from common import ROOT,RUN,OUT,REPORT,ledger
from paths import account_cache,result_path
from quant_research.adapters.storage import read_json,write_json,file_hash
from quant_research.continuity.session import reference

script=Path(__file__);ast.parse(script.read_text(encoding='utf-8'))
assert not any(ord(c)<32 and c not in '\n\r\t' for c in script.read_text(encoding='utf-8'))
frozen=read_json(OUT/'private-code-final-check.json')['frozen_economic_code']
assert all(file_hash(script.with_name(n))==v for n,v in frozen.items())
rows=[];examples={};maxq=0;maxmv=0
for i in range(1,6):
    item=f'FIRE71-{i:02}';r=read_json(result_path(item));cache=account_cache(item)
    for role,ref in {**r['accounts'],**r['base_accounts']}.items():
        t,_=cache.load_account(ref['account_id'],ref['identity'],required=True);d=t['daily_equity'].set_index('trade_date');po=t['positions']
        assert not po.duplicated(['trade_date','ts_code']).any()
        q=po[po.position_after.gt(0)].groupby('trade_date').size().reindex(d.index,fill_value=0)
        mv=po[po.market_value.gt(0)].groupby('trade_date').size().reindex(d.index,fill_value=0)
        assert (q==d.positions).all()
        row={'item':item,'role':role,'account_id':ref['account_id'],'quantity_held_slots_max':int(q.max()),'native_daily_positions_max':int(d.positions.max()),'positive_market_value_slots_max':int(mv.max()),'quantity_vs_value_difference_days':int(q.ne(mv).sum())}
        if not role.startswith('base:'):
            assert q.max()<=14;maxq=max(maxq,int(q.max()));maxmv=max(maxmv,int(mv.max()))
        rows.append(row)
        if item=='FIRE71-02' and role=='candidate':
            day=pd.Timestamp('2024-07-01');selected=po[po.trade_date.eq(day)&po.position_after.gt(0)]
            order=t['orders'];order=order[order.trade_date.eq(day)&order.ts_code.isin(['002013.SZ','603227.SH','603629.SH'])]
            examples={'date':'2024-07-01','quantity_held_slots':int(q.loc[day]),'native_daily_positions':int(d.loc[day,'positions']),'positive_market_value_slots':int(mv.loc[day]),'positive_quantity_rows':selected.to_dict(orient='records'),'orders':order.to_dict(orient='records')}
assert len(rows)==130 and maxq==14 and maxmv==13
dest=OUT/'position-count-semantics-v1.json'
write_json(dest,{'scope':'Original unchanged daily_equity.positions equals count(position_after>0); positive market_value count is a distinct metric. All 130 role paths, no execution replay.','non_base_quantity_slots_max':maxq,'non_base_positive_market_value_slots_max':maxmv,'all_non_base_quantity_counts_le14':True,'rows':rows,'original_order_example':examples,'private_script_syntax_and_frozen_economic_hashes_passed':True})
link={'run_id':RUN,'kind':'linked operational interpretation, no new comparison or account','old_inventory_ref':reference(REPORT/'receipts/account-inventory.json'),'old_summary_ref':reference(REPORT/'README.md'),'diagnostic_ref':reference(dest),'quantity_held_slots_max':maxq,'positive_market_value_slots_max':maxmv,'new_account_runs':0,'reason':'Parent original orders revealed native quantity count14 versus positive marked value13. Prior generic statement maximum13slots withdrawn. Original positive-valued inventory field remains valid but does not establish quantity count. Original closeout refs untouched; supplement included in subsequent NAS tree and stable seal.'}
write_json(REPORT/'receipts/position-count-supplement.json',link)
l=ledger();rev=l.store.put('operational_review','bank_fire_cashflow/'+RUN+'/position-count-supplement',link)
assert l.store.get('operational_review','bank_fire_cashflow/'+RUN+'/position-count-supplement')==(link,rev)
text='''# 持仓数量与正市值口径补充

此前评论将“最多13个正市值持仓”泛称“最多13槽”，该泛化撤回。130角色原账复建：daily_equity.positions逐日等于position_after>0的数量持仓数；非Base数量持仓最多14，正市值持仓最多13，仍符合原14槽。旧account-inventory.actual_positive_slot_maxima字段确为正市值口径，保留原字节和原生结案证据，不改账户、门或结论。

FIRE71-02 candidate在2024-07-01有14个数量持仓、13个正市值持仓；002013退出因missing_execution_quote未成交，603227因suspended未成交，603629部分成交。零市值持仓、未成功退出及部分买入不可从正市值统计抹除。逐项130角色两种最大值、原14持仓行及订单列在artifacts/position-count-semantics-v1.json，摘要及旧引用的SHA关联见receipts/position-count-supplement.json。

父纠正在原生closeout固定证据集验证期间收到，本补充以新文件/operational_review关联，随后整树NAS归档和独立回读覆盖；不重开completed任务、不重算任何账户。旧私有代码均保持，新补充脚本语法/控制字符及三个冻结经济代码SHA已核。研究资格、全期/新规则经济关闭不变。
'''
(REPORT/'position-count-supplement.md').write_text(text,encoding='utf-8')
print({'roles':len(rows),'quantity_max':maxq,'positive_value_max':maxmv,'example_quantity':examples['quantity_held_slots'],'example_positive_value':examples['positive_market_value_slots'],'mysql_revision':rev},flush=True)
