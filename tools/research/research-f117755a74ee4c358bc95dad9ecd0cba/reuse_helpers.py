"""Explicit local reuse of prior native book/review/closeout helpers."""
from common import *
prior_run='research-0c4ab69b1e1c4eb988c76472f858487f'
for name in ('paths.py','book_checks.py','review.py','finalize.py','final_timing.py','stable_seal.py','static_check.py'):
    source=ROOT/'tools/research'/prior_run/name;target=Path(__file__).with_name(name)
    text=source.read_text(encoding='utf8').replace(prior_run,RUN).replace('FIRE70','FIRE71').replace("'round':70","'round':71").replace('新建task71','新建task72').replace('source_rules.py','sources_v3.py').replace('source-audit-v3.json','source-audit-v2.json').replace('plan-v2.md','plan.md')
    if name=='review.py':
        start=text.index('PARENT_ROLES=');end=text.index('from paths import',start)
        text=text[:start]+"PARENT_ROLES=dict(zip(policy.KEYS,['同池负实际金额CV²；control平均金额、extra负max/mean','同更窄信用共同池40%股票预算的旧F64应收正部扩张公式；control实收增量、extra负三项扩张正部','去年同季CFO/所选年度t前一年资产；control当前单季、extra年度同比CFO变化','负过去流通占比；control负当前占比、extra负总股数相对变化，均独立量化1e-5','同配对右端的负下跌均幅；control右端金额与右损失同期负相关、extra左金额均值']))\nROLE_LEAD=dict(zip(policy.KEYS,['未去趋势的金额自身相邻关联，不证明持续参与。前两共同已实付率暖机。','客户三项账面代理缺失不填0，惩罚同比正部扩张，不证明同信用风险或保理现金。','最新单季与去年同季的CFO变化，同比只减轻常规季节性；分母为所选年度t的上一年度资产，可能早于最新季度。','同日流通/总市值比变化，不是自由流通或解禁现金；独立量化原始差/水平/总股数变化，零组仍在池。送转/总股本/源分类混淆保留。前两共同暖机。','金额左端与下跌右端跨时点负关联。左右下跌方差均检查，左损失条件属额外保守源筛选；不是逐日预测或因果模型。前两共同暖机。']))\n\n"+text[end:]
    if name=='static_check.py':text=text.replace('formula', 'formula')
    target.write_text(text,encoding='utf8')
print('Native helpers explicitly reused; current study/policy/source remain own definitions',flush=True)
