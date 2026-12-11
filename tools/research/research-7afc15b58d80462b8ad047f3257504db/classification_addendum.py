from common import *
from quant_research.adapters.storage import read_json,write_json
from quant_research.continuity.session import reference
from datetime import datetime,timezone
for i in (2,3):
    item=f'FIRE74-{i:02}';folder=REPORT/'candidates'/item;old=folder/'judgment.json';n=read_json(old);diag=read_json(OUT/'analysis'/item/'classification-gap.json')
    held={r:v['net_contribution_cny'] for r,v in diag['roles'].items() if v['codes']};text=f" 收益后只读完整分类核查：实际非银金融入池代码及形成数{diag['source_code_formation_counts']}，各实际持有角色情景净贡献{held}元，逐代码/会话详见classification-gap.json。继承flag和行业名称正则未完整排除该总类，不能称已验证全非金融共同池；中央资产合同无此全局排除，冻结源池/目标/账户不改。金融公司合并经营现金或CE可比性不足限制机制归因。"
    n['mechanism']+=text;n['unresolved']+=' 实际非银金融标签/继承正则分类缺口，收益后解释补充而非候选修复。'
    reason='Only actual inherited industrylabel coverage and holdings attribution added, no economics/account change.'
    if i==3:
        assert '70.526%' in n['controls'];n['controls']=n['controls'].replace('70.526%','70.619%');reason+=' Correct prior human Base doublefee coverage typo70.526% to native70.6191248658%; ordinary71.264 unchanged.'
    write_json(folder/'judgment-classification-v2.json',n)
    write_json(folder/'explanation-correction.json',{'at_utc':datetime.now(timezone.utc).isoformat(),'original_judgment_ref':reference(old),'original_review_ref':reference(folder/'review.md'),'new_judgment_ref':reference(folder/'judgment-classification-v2.json'),'classification_ref':reference(OUT/'analysis'/item/'classification-gap.json'),'reason':reason,'scope':'No source/formula/target/frozen account/qualification/result change. M remains same comparison.'})
    print(item,'associated classification explanation ready',flush=True)
