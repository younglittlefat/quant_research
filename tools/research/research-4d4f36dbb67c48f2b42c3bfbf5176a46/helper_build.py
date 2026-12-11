"""Adapt account-reading helpers, with explicit current-role semantics."""
from common import *
import ast
from quant_research.adapters.storage import write_json,file_hash
src=ROOT/'tools/research/research-cb18491143564c279d5b771cfd97aa89';dst=Path(__file__).parent
for name in ('paths.py','book_checks.py','reserve_semantics.py','review.py','finalize.py','final_timing.py','stable_seal.py'):
    text=(src/name).read_text(encoding='utf-8').replace('research-cb18491143564c279d5b771cfd97aa89',RUN).replace('FIRE72','FIRE73').replace("'round':72","'round':73")
    if name=='book_checks.py':text=text.replace("'extra','reverse'","'extra','risk','reverse'").replace("'extra','base:candidate'","'extra','risk','base:candidate'").replace('==21','==26').replace("'non_base_roles':21","'non_base_roles':26").replace('21 frozen','26 frozen')
    if name=='reserve_semantics.py':text=text.replace("'extra','base:candidate'","'extra','risk','base:candidate'")
    if name=='review.py':
        a=text.index('PARENT_ROLES=');b=text.index('from paths import',a)
        text=text[:a]+"""PARENT_ROLES=dict(zip(policy.KEYS,['适配同池同日下降条件价格均值；control无条件nextmean，extra原值next低方差，risk负非下降状态nextmean','同池残差同日抵消；control原值同日抵消，extra跨会话桥低方差，risk次会话全日低方差','同池同步peer状态价差；control无条件nextmean，extra原值next低方差，risk自身弱日next价差','正营业成本/旧资产；control负采购现金/旧资产，extra应付/旧资产，riskCFO/旧资产','负下降日比例；control累计有效log变化，extra原值价格低方差，risk负平均余额绝对变化']))
ROLE_LEAD=dict(zip(policy.KEYS,['报告余额状态的跨会话条件价格差，两个条件均值均可驱动；不证明强平或因果。','日内与下一隔夜抵消，桥方差和全日低方差直接控制；未分解账户隔夜PnL。','共同源池每日留一中位数状态的下一会话响应；自己状态对照区分自身均值回归。','现金采购与应计营业成本范围差，VAT、库存、员工、折旧、应付/预付及分类未桥接；非供应商信用释放。','最长连续报告融资余额下降串，缺值/零/正变化中断；离散同分代码可能影响选择，不称真实借款人周转。']))

"""+text[b:]
        text=text.replace("'extra','base:candidate'","'extra','risk','base:candidate'")
        text=text.replace("'extra_control':by['extra'],","'extra_control':by['extra'],'risk_control':by['risk'],")
        text=text.replace('source-audit-v3.json','source-final-audit.json')
    if name=='finalize.py':
        text=text.replace('==21','==26').replace('==130','==155').replace('==105','==130').replace('task73','task74')
        text=text.replace('candidate/control/parent/extra/reverse','candidate/control/parent/extra/risk/reverse')
    if name in ('final_timing.py','stable_seal.py'):text=text.replace('==130','==155').replace('==105','==130')
    ast.parse(text);assert not any(ord(c)<32 and c not in '\n\r\t' for c in text)
    (dst/name).write_text(text,encoding='utf-8')
rows=[]
for p in dst.glob('*.py'):
    text=p.read_text(encoding='utf8');ast.parse(text);assert not any(ord(c)<32 and c not in '\n\r\t' for c in text)
    rows.append({'path':str(p),'sha256':file_hash(p),'syntax':True})
write_json(OUT/'static-check.json',{'engine_changes':False,'rows':rows,'method':'all private Python AST/control-byte verification; source formula identities already audited; native representative seven steps passed'})
print('private helpers adapted, current five roles plus reverse; AST/control bytes passed',flush=True)
