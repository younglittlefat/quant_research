"""Keep all previously bound diagnoses/reviews; associate firstlabel correction."""
from common import *
from quant_research.adapters.storage import read_json,write_json
from quant_research.continuity.session import reference
from datetime import datetime,timezone
import shutil
parent=Path('D:/git/quant-research-fire-ten-20261002-parent/artifacts/fire-ten-rounds-20261002/round06-changing-industry-holder-check.json')
dst=REPORT/'receipts/parent-changing-industry-holder-check.json';assert not dst.exists();shutil.copy2(parent,dst)
for i in (2,3,4):
    item=f'FIRE74-{i:02}';folder=REPORT/'candidates'/item;old=folder/'judgment.json';n=read_json(old);diag=read_json(OUT/'analysis'/item/'classification-gap-v2.json');suffix='classification-v3' if i in (2,3) else 'classification-v2'
    previous=folder/('review-classification-v2.md' if i in (2,3) else 'review.md')
    held={r:v['whole_window_net_code_contribution_cny'] for r,v in diag['roles'].items() if v['codes']}
    if i==3:n['controls']=n['controls'].replace('70.526%','70.619%')
    if i==4:n['mechanism']=n['mechanism'].replace('parent普通000617/600621净贡献22614.40/-6833.76元','parent普通000617/000935/600621全期代码净贡献22614.40/25853.13/-6833.76元')
    n['mechanism']+=f" 关联最终分类勘误：原辅助脚本每代码首标签映射被撤回，不代表全期行业。逐形成共同池20/69/56代码覆盖保持，各角色收益归因改为本窗17形成日任一曾标非银金融代码的全期代码贡献{held}元，明确不是当期金融行业损益。变化时间逐形成标签列于classification-gap-v2.json；000935和600517变类，02/03实际持股贡献不受首标签缺口影响，04parent遗漏000935，五情景贡献25853.13/25083.97/26944.91/20572.26/20780.11元，且实际持有均在变类之后。000935首变标签2023-07-10、6005172022-08-03为源表记录日，未据此认定时点认证；父独立原件保留。候选/对照账簿未变，不把全期代码盈利解释为变行业因果。"
    n['unresolved']+=' 源行业标签跨formation变化，最终全期代码贡献投影不是当期金融行业损益；供应商行业分类时点认证仍缺。'
    np=folder/('judgment-'+suffix+'.json');assert not np.exists();write_json(np,n)
    correction={'at_utc':datetime.now(timezone.utc).isoformat(),'original_judgment_ref':reference(old),'previous_review_ref':reference(previous),'original_diagnostic_ref':reference(OUT/'analysis'/item/'classification-gap.json'),'new_diagnostic_ref':reference(OUT/'analysis'/item/'classification-gap-v2.json'),'new_judgment_ref':reference(np),'parent_independent_ref':reference(dst),'reason':'Inherited firstcode label cannot classify wholeperiod; association retains all original bytes. Correct role codeprojection and04parent missing000935.02/03 originalactualheld totals unchanged;03previousBasecost coverage typo remains explicitly corrected.','scope':'No source/formula/targets/account/result/qualification changes; no new mechanism/comparison or researchclock restart.'}
    cp=folder/'explanation-correction-classification-v3.json';assert not cp.exists();write_json(cp,correction)
    if i==4:
        generic=folder/'explanation-correction.json';assert not generic.exists();write_json(generic,correction)
    print(item,'final associated changing-label explanation ready',flush=True)
