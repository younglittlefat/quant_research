from common import *
import json,sys
index=int(sys.argv[1]);defs=read_json(ART/'active-designs-v3.json');d=defs['definitions'][index-1];f=ART/'candidates'/d['item_id'];rp=REPORT/'candidates'/d['item_id'];l=MySQLResearchLedger(LANE,workspace=ROOT);assert d['trial_id'] not in l.status()['state']['trials'];plan=read_json(f/'plan-input.json');direction=read_json(f/'direction-final.json');h=d['hypothesis'];original=ref(f/'plan-input.json');plan.update(expected=h,diagnostic_question=h);plan['experiment']['hypothesis']=h;plan['feasibility']['question']=h;direction['mechanism']=h;direction['feasibility']['question']=h
# v3 controlling note/provider says fixed six sectors each1/60. Correct retained primary prose to this same declared budget, not a target change.
for row in defs['definitions']:
 if row.get('budget_revision'):
  row['formula']=row['formula'].replace('fixed六行业各5%+TEN90%','fixed六行业各1/60+TEN90%').replace('fixed行业各5%+TEN90%','fixed行业各1/60+TEN90%')
if d.get('budget_revision'):
 corrected=defs['definitions'][index-1]['formula'];plan['experiment']['formula']=corrected;plan['selection_card']['mechanism_difference']=corrected;direction['difference']=corrected
text='# 正式登记字段关联更正\n\n原冻结/盲目标后、正式trial及账户前，h补为实际经济句，原h仅标题保留。02/03经济90/10修订已另存v3和独立provider，本次只校正文书：原正文fixed六行业各5%+TEN90%与明确v3覆盖句不一致，正式登记为各1/60+TEN90%，与已冻结provider及目标相同。其他候选不改变经济定义；没有重算任何目标。\n\n'+h+'\n\n原plan-input SHA '+original['sha256']+'\n';(rp/'hypothesis-addendum.md').write_text(text,encoding='utf8',newline='\n');plan['data_refs'] += [original,ref(rp/'hypothesis-addendum.md'),ref(Path(__file__))]
for n,v in [('plan-final-registration.json',plan),('direction-final-registration.json',direction)]:assert not(f/n).exists();write_json(f/n,v)
write_json(rp/'metadata-correction.json',{'original_plan_ref':original,'original_frozen_definitions_ref':ref(ART/'frozen-designs.json'),'economic_budget_revision_separate':d.get('budget_revision'),'target_already_generated':True,'formal_trial_or_accounts_before_correction':False,'provider_economics_changed_by_this_step':False,'target_recomputed':False,'new_hypothesis':h})
if not(ART/'registration-definitions.json').exists():write_json(ART/'registration-definitions.json',defs)
print(json.dumps({'item_id':d['item_id'],'hypothesis':h},ensure_ascii=False))
