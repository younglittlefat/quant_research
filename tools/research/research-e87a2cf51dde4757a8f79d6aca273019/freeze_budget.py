from common import *
from copy import deepcopy
import json
P=load('aer248_budget_v3',CODE/'provider-v3.py');l=MySQLResearchLedger(LANE,workspace=ROOT)
with session.session_scope(l) as timer,timer.stage('capital_budget_repair_freeze'):
 defs=read_json(ART/'metadata-designs-v2.json');assert not (ART/'active-designs-v3.json').exists();state=l.status()['state']
 feedback={'approved_draft':ref(REPORT/'plan-draft-v3.md'),'father_feedback':'父核全文及原资本：仅02/03及fixed90TEN/10行业，通过；01/04/05保持原式，原失败不增N，01可能收益暴露不作比例依据，02/03零trial/账户；首项复盘先于第二账户。','source':'parent direct message before revised targets','original_capital_ref':ref(ART/'original-capital-diagnostic.json'),'original_freeze_ref':ref(ART/'frozen-designs.json'),'original_provider_ref':ref(CODE/'provider.py'),'new_provider_ref':ref(CODE/'provider-v3.py')};write_json(REPORT/'receipts/budget-v3-direction.json',feedback)
 for i in (2,3):
  d=defs['definitions'][i-1];f=ART/'candidates'/d['item_id'];rp=REPORT/'candidates'/d['item_id'];assert d['trial_id'] not in state['trials']
  p=read_json(f/'probe-plan.json');dr=read_json(f/'direction-input.json');ps=read_json(f/'providers.json');note=' 收益前资本经济修订v3：仅本项原70TEN/30行业改为90TEN/10行业，top2各5%，fixed六行业各1/60；原零账户失败保留不增候选数，其他公式、准入/费用/风险/事件/功效不变。'
  formula=d['formula'].replace('70TEN/30行业','90TEN/10行业').replace('TEN70%','TEN90%').replace('各15%','各5%').replace('各5%+70TEN','各1/60+90TEN')+note
  # Original exact prose retained as linked bytes; explicit v3 overrides all old70/30 references in formula.
  d.update(formula=formula,provider_file='provider-v3.py',target_directory='budget-v3-targets',human_plan='plan-budget-v3.md',budget_revision='v3',original_definition_ref=ref(ART/'frozen-designs.json'))
  for role in P.ROLES[d['kind']]:ps[role]['entrypoint']=ref(CODE/'provider-v3.py');ps[role]['strategy_id']+='/budget-v3'
  p.update(candidate=ps['information'],controls={r:ps[r] for r in P.ROLES[d['kind']] if r!='information'})
  p['experiment'].update(formula=formula,formula_key=p['experiment']['formula_key']+'_budget_v3',hypothesis=d['hypothesis']);p['selection_card']['mechanism_difference']=formula;p['selection_card']['matched_controls']='matched同90/10预算top2，fixed六行业各1/60+90TEN，ten全TEN，各三情景共同ready';p['memory_application']+=note;p['expected']=d['hypothesis'];p['diagnostic_question']=d['hypothesis'];p['feasibility']['question']=d['hypothesis'];dr.update(difference=formula,mechanism=d['hypothesis']);dr['feasibility']['question']=d['hypothesis']
  (rp/'plan-budget-v3.md').write_text('# '+d['name']+'：90/10收益前修订\n\n'+formula+'\n\n'+(REPORT/'plan-draft-v3.md').read_text(encoding='utf8'),encoding='utf8',newline='\n')
  p['data_refs'] += [ref(REPORT/'receipts/budget-v3-direction.json'),ref(rp/'plan-budget-v3.md'),ref(CODE/'provider-v3.py'),ref(ART/'original-capital-diagnostic.json'),ref(f/'probe-plan.json'),ref(f/'providers.json')]
  for name,value in [('probe-plan-budget-v3.json',p),('direction-input-budget-v3.json',dr),('providers-budget-v3.json',ps)]:assert not(f/name).exists();write_json(f/name,value)
 write_json(ART/'active-designs-v3.json',defs);print(json.dumps({'ref':ref(ART/'active-designs-v3.json'),'provider_ref':ref(CODE/'provider-v3.py'),'changed':[2,3]}))
