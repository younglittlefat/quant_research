from pathlib import Path
import json
from quant_research.adapters.storage import read_json,write_json
R=Path.cwd();run='research-82363f2af56c47d2acab6975598d0ac5';A=R/'artifacts/research-sessions'/run;P=R/'reports'/run
v=read_json(A/'candidates/AER245-05/evaluation/development-review.json');p=P/'candidates/AER245-05/analysis.json';a=read_json(p);g=[v['comparisons']['fixed:'+s]['annual_return_gap'] for s in ('normal','cost','delay')]
if all(x<0 for x in g):judgment='候选三情景净年化均低于固定各半，超出先前beta估计的误差排序没有给该静态机会成本带来净择时增量。'
elif all(x>0 for x in g):judgment='候选三情景净年化均高于固定各半，存在相对该静态机会成本的已曝光净择时线索，仍须对原始动量、Base及原科学门分别判断。'
else:judgment='候选对固定各半的净年化差随情景反转，没有建立持续的静态机会成本优势。'
a['decision']+=' '+judgment+' 该结论针对本冻结实现，不据已曝光结果再调beta窗、信号窗或70/30；beta估计变化、资产暴露和风险cap/现金仍不能被解释为已剥尽市场风险。'
assert '四角色同609日' in a['controls_and_qualification'];write_json(p,a);print(json.dumps({'fixed_gap_pp':[round(x*100,3) for x in g],'specific_fixed_judgment':judgment},ensure_ascii=False))
