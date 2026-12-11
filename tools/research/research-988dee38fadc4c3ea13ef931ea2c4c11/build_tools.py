from pathlib import Path
import json
R=Path.cwd().resolve();RUN='research-988dee38fadc4c3ea13ef931ea2c4c11';C=R/'tools/research'/RUN;A=R/'artifacts/research-sessions'/RUN
old=R/'tools/research/research-82363f2af56c47d2acab6975598d0ac5'
def write(name,s):(C/name).write_text(s,encoding='utf-8',newline='\n')
write('common.py', '''from pathlib import Path
import importlib.util,sys
ROOT=Path(__file__).resolve().parents[3];RUN='research-988dee38fadc4c3ea13ef931ea2c4c11';ART=ROOT/'artifacts/research-sessions'/RUN;REPORT=ROOT/'reports'/RUN;CODE=ROOT/'tools/research'/RUN;LANE='adaptive_etf_rotation'
sys.path.insert(0,str(ROOT/'tools'));sys.path.insert(0,str(CODE))
from quant_research.adapters.storage import read_json,write_json,file_hash
from quant_research.continuity import session
from quant_research.continuity.central_ledger import MySQLResearchLedger
ref=session.reference
OLD240=ROOT/'tools/research/research-e49bca5b589040df93b7605390b0ad6f/provider.py'
OLD245=ROOT/'tools/research/research-82363f2af56c47d2acab6975598d0ac5/provider-bound.py'
def load(name,path):
 spec=importlib.util.spec_from_file_location(name,path);m=importlib.util.module_from_spec(spec);sys.modules[name]=m;spec.loader.exec_module(m);return m
def provider():
 load('aer240_frozen',OLD240);load('aer245_frozen',OLD245);return load('aer246_frozen',CODE/'provider.py')
''')
write('test_private.py', '''from common import *
import numpy as np,ast,pytest
p=provider()
import multi_control_evaluation as m
from quant_research.core.experiment import EvidenceError

def test_nonzero_leg_cost_and_projection():
 assert p.nominal_cost([0,0],1)==0 and p.nominal_cost([.2,.2],0)==0
 assert abs(p.nominal_cost([.2,.2],1)-.00028)<1e-12
 w=p.project([1,10,100],.1,.6);assert abs(w.sum()-1)<1e-10 and w.min()>=.1-1e-12 and w.max()<=.6+1e-12

def test_rc_diagonal_and_singular_fallback():
 z=p.rc_balance(np.diag([1.,4.,9.]));assert z is not None
 w,res=z;assert res<1e-10 and np.allclose(w,[6/11,3/11,2/11],atol=1e-6)
 assert p.rc_balance(np.ones((3,3))) is None

def test_original_scientific_activity_and_gates_ast_identical():
 old=ast.parse((ROOT/'tools/aer_development_evaluation.py').read_text(encoding='utf-8'));new=ast.parse((CODE/'multi_control_evaluation.py').read_text(encoding='utf-8'))
 def assignments(tree,name):return [ast.dump(n,include_attributes=False) for n in ast.walk(tree) if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id==name for t in n.targets)]
 for name in ('activity','target_passed','gates','implementation','feasibility','passed','scenarios','identities'):assert assignments(old,name)==assignments(new,name),name
 for name in ('target_activity','required_sleeve_feasibility','required_sleeve_participation'):
  a=next(n for n in old.body if isinstance(n,ast.FunctionDef) and n.name==name);b=next(n for n in new.body if isinstance(n,ast.FunctionDef) and n.name==name);assert ast.dump(a,include_attributes=False)==ast.dump(b,include_attributes=False)

def test_additional_control_is_required(monkeypatch):
 mandate=read_json(ART/'contract.json');providers={'deployed':mandate['benchmarks']['deployed'],'information':{'id':'candidate'},'matched':{'id':'primary'},'fixed':{'id':'extra'}}
 plan={'trial_id':'fixture','comparison_protocol':'descriptive_comparison_v1','kind':'diagnostic','stage':'development','candidate':providers['information'],'controls':{k:providers[k] for k in ('matched','fixed')}}
 class Ledger:
  def status(self):return {'state':{'trials':{'fixture':plan}}}
 refs=[{'sha256':file_hash(x)} for x in (CODE/'multi_control_evaluation.py',Path(m.effectiveness.__code__.co_filename),Path(m.account_pnl.__code__.co_filename))]
 req={'mandate':mandate,'data_refs':refs};monkeypatch.setattr(m,'request_for',lambda *args:req)
 assert m.descriptive_request(Ledger(),ROOT,mandate,providers,plan,'matched')==req
 with pytest.raises(EvidenceError):m.descriptive_request(Ledger(),ROOT,mandate,{k:v for k,v in providers.items() if k!='fixed'},plan,'matched')
''')
qa=(old/'qa.py').read_text(encoding='utf-8').replace('research-82363f2af56c47d2acab6975598d0ac5',RUN);write('qa.py',qa)
review=(old/'review-v4.py').read_text(encoding='utf-8').replace('research-82363f2af56c47d2acab6975598d0ac5',RUN).replace('active-designs-v4.json','active-designs.json').replace('providers-final-v2.json','providers-final.json');write('review.py',review)
runner=(old/'runner-v5.py').read_text(encoding='utf-8').replace('research-82363f2af56c47d2acab6975598d0ac5',RUN).replace('active-designs-v4.json','active-designs.json').replace('direction-final-v3.json','direction-final.json').replace('plan-input-v4-final.json','plan-input.json').replace('registered-plan-v2.json','registered-plan.json').replace('providers-final-v2.json','providers-final.json');write('runner.py',runner)
print(json.dumps({'prepared_scripts':sorted(p.name for p in C.glob('*.py')),'targets_or_returns':False}))