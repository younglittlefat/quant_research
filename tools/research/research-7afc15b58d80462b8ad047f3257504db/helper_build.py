"""Adapt prior read-only account reporters to FIRE74's actual necessary roles."""
from common import *
import ast
prior=ROOT/'tools/research/research-4d4f36dbb67c48f2b42c3bfbf5176a46';dest=Path(__file__).parent
roles="normal_roles(KEY_BY_ITEM[item])+['base:candidate']"
for name in ('book_checks.py','review.py','reserve_semantics.py','book_diagnostics.py'):
    text=(prior/name).read_text(encoding='utf-8-sig').replace('research-4d4f36dbb67c48f2b42c3bfbf5176a46',RUN).replace('FIRE73','FIRE74')
    if name=='review.py':
        text=text.replace('ledger,policy','ledger,policy,normal_roles')
        start=text.index('PARENT_ROLES=');end=text.index('\nfrom paths',start)
        text=text[:start]+"PARENT_ROLES=dict(zip(policy.KEYS,['同池负最长下降串；control正下降数量、extra负条件CV²、risk原值全日价格低方差','负列示税费返还/上年资产；control经营净现金/上年资产','负货币资金/上年资产；control现金及现金等价物/上年资产','负吸收投资到账/上年资产；control经营净现金/上年资产','负下行beta；control正上行beta、extra负全日beta、risk原值自身低方差']))\nROLE_LEAD=dict(zip(policy.KEYS,['报告融资余额下降幅度HHI，数量与条件离散度的合成，恒等式已核；不证明实际偿债。','经营净现金剔已列税费返还，限定明确报告共同池；返还可持续，非经常现金恒等式。','现金等价物与货币资金两表范围差；不直接定义受限资金或资源质量。','内部经营现金与少吸收合并投资的共同名单；非母公司稀释、因果或min最优证明。','固定共同源池留一peer的上下行斜率差；每股自身有效pair分母，旧单边beta直接控制。']))\n"+text[end:]
        text=text.replace("['control','parent','extra','risk','base:candidate']","policy.CONTROLS[KEY_BY_ITEM[item]]+['base:candidate']")
        start=text.index("    for role in ['candidate_withdrawal'");end=text.index("        t=books[role]",start)
        text=text[:start]+"    for role in [p+s for p in "+roles+" for s in ('_withdrawal','_withdrawal_cost')]:\n"+text[end:]
        text=text.replace("['candidate','control','parent','extra','risk','base:candidate']",roles)
        text=text.replace("'extra_control':by['extra'],'risk_control':by['risk']","'extra_control':by.get('extra'),'risk_control':by.get('risk')")
        text=text.replace("[p.parent.name for root in (OUT/'campaign',OUT/'campaign-v2') for p in (root/'bank_fire_cashflow/items').glob('*/result.json')]","[p.parent.name for p in (OUT/'campaign').glob('*/bank_fire_cashflow/items/*/result.json')]")
        text=text.replace('source-final-audit.json','source-audit-v1.json')
    if name=='book_checks.py':
        text=text.replace('from study import OUT','from study import OUT,normal_roles,jobs,policy\nKEY_BY_ITEM={f\'FIRE74-{i:02}\':k for i,k in enumerate(policy.KEYS,1)}')
        text=text.replace('assert len(records)==26','assert len(records)==len(jobs(KEY_BY_ITEM[item]))')
        text=text.replace("('control','parent','extra','risk','base:candidate')","policy.CONTROLS[KEY_BY_ITEM[item]]+['base:candidate']")
        text=text.replace("'non_base_roles':26","'non_base_roles':len(records)")
        text=text.replace("'26 frozen nonBase participation checks passed; active/warmup own-delay slices reconciled'","str(len(records))+' frozen nonBase participation checks passed; active/warmup own-delay slices reconciled'")
    if name=='reserve_semantics.py':
        text=text.replace('from study import OUT','from study import OUT,normal_roles,policy\nKEY_BY_ITEM={f\'FIRE74-{i:02}\':k for i,k in enumerate(policy.KEYS,1)}')
        text=text.replace("('candidate','control','parent','extra','risk','base:candidate')",roles)
    ast.parse(text);(dest/name).write_text(text,encoding='utf-8')
print('FIRE74 four bookreporters adapted andASTchecked, no account read or targets',flush=True)
