from pathlib import Path
from copy import deepcopy
import json
from quant_research.adapters.storage import read_json,write_json
from quant_research.continuity import session
ROOT=Path.cwd();RUN='research-3ca2a28961a14363ab020bab0fbc892d';ART=ROOT/'artifacts/research-sessions'/RUN;REPORT=ROOT/'reports'/RUN;CODE=ROOT/'tools/research'/RUN;ref=session.reference
old=(CODE/'provider_v2.py').read_text(encoding='utf-8');a='    "bond_equity_risk_share": {';assert old.count(a)==1
old=old.replace(a,'    "gold_bond_relative_momentum": {\n        "information": {GOLD: "new_trade", BOND: "new_trade"},\n        "matched": {BOND: "holding"},\n    },\n'+a)
a='        else:\n            raise ValueError(kind)';assert old.count(a)==1
branch='''        elif kind == "gold_bond_relative_momentum":
            gold_ret = compound(r, GOLD)
            bond_ret = compound(r, BOND)
            selected = GOLD if gold_ret > bond_ret and gold_ret > 0 else BOND
            weights, parent = {selected: 1.}, {BOND: 1.}
            row.update(gold_return20=gold_ret, bond_return20=bond_ret, selected=selected,
                       parent=BOND, gold_advantage=gold_ret-bond_ret)
'''
new=old.replace(a,branch+a);p=CODE/'provider_v4.py';assert not p.exists();p.write_text(new,encoding='utf-8')
assert new.count('gold_bond_relative_momentum')==2
history=[ROOT/'reports/research-b6082933c3a34069906a2dc5988c3ced/candidates/AER221-02/plan.md',ROOT/'reports/research-b6082933c3a34069906a2dc5988c3ced/candidates/AER221-02/review.md',ROOT/'reports/research-33a4760ad59d4a6aae66a38d947b3687/candidates/AER225-05/review.md']
item='AER226-07';folder=ART/'candidates'/item;report=REPORT/'candidates'/item;folder.mkdir(parents=True,exist_ok=True);report.mkdir(parents=True,exist_ok=True)
d={'item_id':item,'kind':'gold_bond_relative_momentum','allocation':'additional_independent_exploration','name':'黄金相对可投资国债领先时防御资产切换',
'hypothesis':'黄金可对抗部分债券机会成本，但只有相对可投资国债确实领先且本身上涨时才配置，可能改善静态国债组合的净收益与风险；高波动、额外换仓与现金也可能吞噬收益。',
'formula':'每个T收盘日以已观察到的518880与511260近20日小数总收益分别复利；若黄金收益严格高于国债且黄金收益>0，则原始100%518880，否则原始100%511260；必要强对照始终原始100%511260。每角色乘真实每日Base当期gross，再分别以44资产近63日样本协方差向下封顶。预热或真实观察不足回退当日Base；T+1/T+2原生100份整手与原费用。',
'history':'AER221-02四载体国债收益门槛趋势配置不及其零门槛控制，尤其黄金增量受损；AER225-05股金同涨配置三情景皆败简单权益控制。本项不混权益、不逆波分配、不比较黄金绝对趋势与零门槛，而独立检验黄金相对固定国债的防御资产选择。属于已知相对动量家族，旧历史检索覆盖有界，不能宣称首创。',
'falsifier':'若黄金实际新买和国债实际新买未发生则实施失败；若候选对固定国债和每日Base的普通净收益风险、20bps成本或T+2压力没有共同价值，或原活动/功效/PIT/容量/未来确认门未过，则不能替代。'}
write_json(CODE/'design07.json',d)
common=read_json(ART/'frozen-extension.json')['common']
(report/'plan.md').write_text('# '+d['name']+'：第07项收益前冻结计划\n\n'+d['hypothesis']+'\n\n'+d['formula']+'\n\n历史证据与区别：'+d['history']+'\n\n可推翻：'+d['falsifier']+'\n\n'+common+'\n\n07在原06与修复结果已暴露后选题；此项自身目标与收益尚未计算，后验选题风险仍须在结论说明，绝不称样本外。\n',encoding='utf-8')
oldplan=read_json(ART/'candidates/AER226-06/registered-plan.json');oldprovider=read_json(ART/'candidates/AER226-06/providers-final.json')
providers={'deployed':oldprovider['deployed']}
for role in ('information','matched'):
 x=deepcopy(oldprovider[role]);x['entrypoint']=ref(p);x['strategy_id']='AER226/gold_bond_relative_momentum/'+role;x['config']['kind']=d['kind'];x['config']['role']=role;providers[role]=x
plan=deepcopy(oldplan);tid='AER226-GOLD_BOND_RELATIVE_MOMENTUM-DEVELOPMENT';direction='aer226-gold-bond-relative-momentum-same-risk'
plan.update(trial_id=tid,direction_id=direction,expected=d['hypothesis'],falsifier=d['falsifier'],memory_application=d['history'],candidate=providers['information'],controls={'matched':providers['matched']},required_instruments={'information':['518880.SH','511260.SH'],'matched':['511260.SH']},diagnostic_code_ref=ref(Path(__file__)))
plan.pop('repair_of',None);plan.pop('repair_reason',None);plan.pop('repair_refs',None)
plan['experiment'].update(item_id=item,mechanism=d['name'],hypothesis=d['hypothesis'],falsifier=d['falsifier'],formula=d['formula']+' '+common,formula_key='aer226_gold_bond_relative_momentum_same_risk_v1',historical_delta=d['history'])
card=plan['selection_card'];card.update(classification='variant',research_allocation=d['allocation'],parent_mechanism=d['kind'],mechanism_difference=d['formula'],history_application=d['history'],history_refs=[ref(x) for x in history],matched_controls=d['formula']+' Actual deployed Base and fixed-bond matched role in all three native scenarios.',falsifier=d['falsifier'])
feas=deepcopy(plan['feasibility']);feas.update(parent_mechanism=d['kind'],history_refs=[ref(x) for x in history],question=d['hypothesis'],decision='bounded_probe',effective_events=None,effective_events_unit='unknown until return-blind target probe',reason='Selected gold and bond source identities, units, timing and cohort coverage already verified; first-vintage and exact opening depth remain unproved.',next_step='Probe target events, prefix invariance and first-positive 5万元整手 before registering a legal descriptive comparison.')
plan['feasibility']=feas
plan['data_refs']=[ref(report/'plan.md'),ref(CODE/'design07.json'),ref(p),ref(ART/'source-check.json'),ref(ART/'source-units-window.json'),*[ref(x) for x in history],ref(ROOT/'tools/aer_development_evaluation.py'),ref(ROOT/'tools/aer_a12_decomposition.py'),ref(ROOT/'tools/closeout.py')]
direction_payload={'direction_id':direction,'mechanism':d['hypothesis'],'difference':d['formula'],'classification':'variant','scope':{'assets':read_json(ART/'contract.json')['constraints']['assets'],'holding_sessions':1,'max_gross':1.,'tushare_points':8000},'data_status':'available','first_falsifier':d['falsifier'],'priority_reason':'Additional distinct defensive asset selection after 06 implementation failure; history and all execution constraints fixed before its own targets or returns.','memory_query':'gold bond relative momentum','memory_application':d['history'],'history_refs':[ref(x) for x in history],'feasibility':feas}
write_json(folder/'probe-plan.json',plan);write_json(folder/'providers.json',providers);write_json(folder/'direction-input.json',direction_payload)
write_json(ART/'frozen-07.json',{'definition':d,'plan_ref':ref(folder/'probe-plan.json'),'provider_ref':ref(p),'source_ref':ref(ART/'source-check.json'),'historical_refs':[ref(x) for x in history],'own_targets_or_returns_seen_before_freeze':False,'prior_06_returns_already_exposed':True})
print(json.dumps({'frozen':item,'trial_id':tid,'provider':ref(p)},ensure_ascii=False))


