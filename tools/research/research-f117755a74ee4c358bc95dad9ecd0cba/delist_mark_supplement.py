"""Original delist mark convention and contribution limitation; no account or task replay."""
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
item='FIRE71-02';r=read_json(result_path(item));rows={};pnl={};mark=ROOT/'src/quant_research/markets/book.py'
for role in ('candidate','parent'):
    ref=r['accounts'][role];assert ref['identity']['computation_files']['markets/book.py']==file_hash(mark)
    t,_=account_cache(item).load_account(ref['account_id'],ref['identity'],required=True);po=t['positions'];z=po[po.ts_code.eq('002013.SZ')]
    pnl[role]=float(z.pnl_contribution_cny.sum())
    rows[role]={'account_id':ref['account_id'],'issuer_total_book_net_pnl_cny':pnl[role],
                'around_first_zero_mark':z[z.trade_date.between(pd.Timestamp('2023-03-15'),pd.Timestamp('2023-03-20'))].to_dict(orient='records')}
assert abs(pnl['candidate']-(-40085.44545))<1e-6 and abs(pnl['parent']-7366.877)<1e-6
gap=read_json(OUT/'analysis'/item/'metrics.json')['contribution_differences']['parent']['net_pnl_difference_cny'];single=pnl['candidate']-pnl['parent']
assert abs(single)>abs(gap)
dest=OUT/'delisted-mark-observation-v1.json'
write_json(dest,{'item':item,'mark_code_ref':reference(mark),'actual_account_code_identity_verified':True,'issuer':'002013.SZ','rows':rows,'single_issuer_difference_cny':single,'whole_portfolio_parent_difference_cny':gap,'other_assets_contribution_difference_cny':gap-single,'scope':'Original frozen mark on registered delist/no valid close is zero; book convention is not proof of real economic settlement/conversion value. Contributions summed, not an issuer-removal backtest. Real corporate-action settlement/conversion not verified; economic causal conclusion limited.'})
link={'run_id':RUN,'kind':'linked operational economic interpretation after original completed closeout','original_review_ref':reference(REPORT/'candidates'/item/'review.md'),'reserve_correction_ref':reference(REPORT/'candidates'/item/'review-reserve-v2.md'),'original_metrics_ref':reference(OUT/'analysis'/item/'metrics.json'),'diagnostic_ref':reference(dest),'new_account_runs':0,'formal_replacements':0,'reason':'Parent original mark review: single issuer frozen zero mark dominates parent gap; exact implementation not promoted under frozen convention, but broad credit causality not established and actual economic value cannot be called zero. New traceable corporate-action cash/share-conversion evidence required to change interpretation; no deletion replay or task reopening.'}
write_json(REPORT/'receipts/delist-mark-supplement.json',link)
l=ledger();rev=l.store.put('operational_review','bank_fire_cashflow/'+RUN+'/delist-mark-supplement',link)
assert l.store.get('operational_review','bank_fire_cashflow/'+RUN+'/delist-mark-supplement')==(link,rev)
report=f'''# FIRE71-02 退市估值口径与经济解释限制

关闭/不晋级结论限定为本轮冻结原账及其退市估值合同。原CashMarket.mark在已登记delist后无有效close时记0，源代码SHA与candidate/parent原account computation identity一致；没有修改引擎或重算账户。

candidate的002013在2023-03-16仍3500股×10.78=37730元，3月17日仍3500股但估值0，当日净贡献-37730元。该股全期净贡献{pnl['candidate']:.5f}元，父{pnl['parent']:.5f}元，单名差{single:.5f}元，大于整组合对父净差{gap:.5f}元。其他资产相加差{gap-single:.5f}元只是贡献恒等式，不是收益后删股或修正账户收益。

因此不能从该净差直接推出三项信用因果失效，旧复盘“当前三项公式不构成旧应收经济改进”的判断须按冻结退市估值口径理解。真实公司行动结算、股份转换或可回收价值尚未核实，账簿记0不能称实际经济价值归零。原全期/新规则、现金和费用数值不改；当前精确定义仍不晋级，科学门、生产及1872参考保持。新可追溯公司行动/结算/股份转换资料才可能改变经济解释，须另按获授权合同路径核准，不在旧窗删名或改门槛。

原review、reserve-v2与原账字节保留；本补充在原生task已completed后以新operational_review关联，并纳入随后整树NAS/独立回读和稳定seal。不重开已完成task，不新增候选、账户或资格。原计时完成后此核查属交付解释工作。
'''
(REPORT/'delist-mark-supplement.md').write_text(report,encoding='utf-8')
print({'issuer_difference':single,'whole_parent_difference':gap,'mysql_revision':rev,'account_replays':0},flush=True)
