"""Adapt already verified read-only native reporters; do not copy economic conclusions."""
from common import *
import ast
prior=ROOT/'tools/research/research-7afc15b58d80462b8ad047f3257504db';dest=Path(__file__).parent
parent_roles=['同pair右端平均符号；control负无条件熵、extra直接持续比例、risk原值右端低方差','同源CFO扣购建现金/上年资产；controlCFO、extra负指定折旧摊销','同池全体peer单因子低beta；control行业单因子、extra原值自身低方差','正历史报价中位数；control正实际平均金额、extra原值自身低方差','负指定折旧摊销及列示减值调节和；control同源间接CFO−合并NP gap、extra间接CFO、risk负合并NP']
leads=['连续非零报价符号的条件熵，零/缺值任端排除不桥接。低熵全符号翻转不变，不证明上涨。','CFO扣三个非缺值非负列示折旧摊销；不包括全部折旧，也非真实维持资本开支。','每形成当时行业标签下的最终共同池留一行业与全体peer带截距联合载荷；非外生行业风险或因果。','实际正金额/正数量有效交易日的恰零分报价变化统计；tick离散、价格水平与陈旧都可能解释。','同现金流表间接CFO减NP和指定非现金调节的部分差额；非完整桥、营运资本或自由现金。']
for name in ('paths.py','book_checks.py','review.py','reserve_semantics.py','book_diagnostics.py'):
    text=(prior/name).read_text(encoding='utf-8-sig').replace('research-7afc15b58d80462b8ad047f3257504db',RUN).replace('FIRE74','FIRE75')
    if name=='review.py':
        start=text.index('PARENT_ROLES=');end=text.index('\nfrom paths',start)
        text=text[:start]+'PARENT_ROLES=dict(zip(policy.KEYS,'+repr(parent_roles)+'))\nROLE_LEAD=dict(zip(policy.KEYS,'+repr(leads)+'))\n'+text[end:]
        text=text.replace('source-audit-v1.json','source-audit-v2.json').replace('[账户前关联修正版](../../plan-v2.md)、','').replace('收益前[原冻结计划]','收益前[冻结计划]')
    ast.parse(text);(dest/name).write_text(text,encoding='utf-8')
print('FIRE75 fivebookreporters adapted andASTchecked, noaccounts read',flush=True)
