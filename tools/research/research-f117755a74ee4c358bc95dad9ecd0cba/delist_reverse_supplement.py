"""Second affected interpretation under the same frozen delist marking convention."""
import ast
from pathlib import Path
import pandas as pd
from common import ROOT,RUN,OUT,REPORT,ledger
from paths import result_path,account_cache
from quant_research.adapters.storage import read_json,write_json,file_hash
from quant_research.continuity.session import reference
script=Path(__file__);text=script.read_text(encoding='utf-8');ast.parse(text)
assert not any(ord(c)<32 and c not in '\n\r\t' for c in text)
assert all(file_hash(script.with_name(k))==v for k,v in read_json(OUT/'private-code-final-check.json')['frozen_economic_code'].items())
item='FIRE71-04';r=read_json(result_path(item));rows={};mark=ROOT/'src/quant_research/markets/book.py'
for role in ('candidate','control','parent','extra','reverse'):
    ref=r['accounts'][role];assert ref['identity']['computation_files']['markets/book.py']==file_hash(mark)
    t,_=account_cache(item).load_account(ref['account_id'],ref['identity'],required=True);z=t['positions'];z=z[z.ts_code.eq('600837.SH')]
    rows[role]={'account_id':ref['account_id'],'issuer_total_book_net_pnl_cny':float(z.pnl_contribution_cny.sum()),
                'positive_quantity_zero_value_days':int((z.position_after.gt(0)&z.market_value.eq(0)).sum()),
                'around_first_zero_mark':z[z.trade_date.between(pd.Timestamp('2025-03-03'),pd.Timestamp('2025-03-05'))].to_dict(orient='records')}
assert abs(rows['reverse']['issuer_total_book_net_pnl_cny']-(-39139.491))<1e-6
assert rows['reverse']['positive_quantity_zero_value_days']==206
assert all(abs(rows[z]['issuer_total_book_net_pnl_cny'])<1e-6 for z in ('candidate','control','parent','extra'))
dest=OUT/'reverse-delisted-mark-observation-v1.json'
write_json(dest,{'item':item,'issuer':'600837.SH','mark_code_ref':reference(mark),'account_code_identity_verified':True,'rows':rows,'scope':'Original registered delist/no valid close zero mark. No actual settlement/conversion value verified. Candidate-versus-reverse sign partly depends on frozen book mark; no value addback or removal counterfactual.'})
link={'run_id':RUN,'kind':'linked operational interpretation under common frozen valuation limit','prior_02_supplement_ref':reference(REPORT/'receipts/delist-mark-supplement.json'),'original_04_review_ref':reference(REPORT/'candidates'/item/'review.md'),'precision_correction_ref':reference(REPORT/'candidates'/item/'review-close-tolerance-v2.md'),'diagnostic_ref':reference(dest),'new_account_runs':0,'reason':'Reverse-only600837 book zero after registered delist contributes to candidate-versus-reverse sign; actual economic settlement/conversion not verified. Three direct controls, qualification and precise closing unchanged. No counterfactual value addback or issuer removal.'}
write_json(REPORT/'receipts/valuation-limit-supplement.json',link)
l=ledger();rev=l.store.put('operational_review','bank_fire_cashflow/'+RUN+'/valuation-limit-supplement',link)
assert l.store.get('operational_review','bank_fire_cashflow/'+RUN+'/valuation-limit-supplement')==(link,rev)
report='''# FIRE71 两条解释路径的冻结估值限制

本补充与[02原账估值限制](delist-mark-supplement.md)属于同一CashMarket.mark冻结合同：已登记delist且无有效close记0。两受影响原账和旧review保留，原代码SHA与各角色account identity一致；真实公司行动结算/股份转换价值未核，不把账簿0称实际经济价值归零。

02 candidate的002013于2023-03-16持3500股×10.78=37730元，3/17账簿记0、当日贡献−37730；单名对父差−47452.32245元大于整组合差−36470.500345元。关闭精确定义、不晋级限定在冻结估值口径，不能由此直接推出三项信用因果失效。

04 reverse的600837于2025-03-03持3400股×10.41=35394元，3/4账簿记0、当日贡献−35394；全期该股−39139.491元、206日仍正数量而零市值。candidate/control/parent/extra该股贡献皆0。原reverse末财富964853.384983元、candidate1027229.301709元；候选强于reverse的符号部分依赖该账簿处理，不能证明流通占比变化的经济方向。三直接控制仍失败，当前关闭/资格不变。

未做零价值加回、删股回测或股份转换假定。改变解释需要新的可追溯公司行动、真实结算/股份转换资料，再按另获授权合同核准；不在旧窗伪造反事实。02已有补充与本04补充由receipts/valuation-limit-supplement.json及operational_review关联，全部纳入本轮整树NAS、独立回读与稳定seal，不重开completed任务或新增账户。长原始持仓/贡献在artifacts两个delisted-mark-observation文件。
'''
(REPORT/'valuation-limit-supplement.md').write_text(report,encoding='utf-8')
print({'reverse_zero_value_days':206,'reverse_issuer_pnl':rows['reverse']['issuer_total_book_net_pnl_cny'],'mysql_revision':rev,'account_replays':0},flush=True)
