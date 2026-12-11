from pathlib import Path
import importlib.util,sys,ast
import numpy as np
import pytest
R=Path(__file__).resolve().parents[3];C=Path(__file__).parent;sys.path.insert(0,str(R/'tools'));sys.path.insert(0,str(C))
import multi_control_evaluation as m
from quant_research.adapters.storage import read_json,file_hash
from quant_research.core.experiment import EvidenceError

def load(name,file):
 s=importlib.util.spec_from_file_location(name,file);x=importlib.util.module_from_spec(s);sys.modules[name]=x;s.loader.exec_module(x);return x
load('aer240_frozen',R/'tools/research/research-e49bca5b589040df93b7605390b0ad6f/provider.py');load('aer245_bound',C/'provider-bound.py');liq=load('liq_test',C/'liquidity_provider.py')

def test_tiny_distinct_positive_scores_change_weights_and_satisfy_kkt():
 k=np.array([1.,2.,4.,8.,16.,32.])*1e-12;w=liq.bounded_inverse(k)
 assert abs(w.sum()-1)<1e-10 and w.min()>=.05 and w.max()<=.35
 assert not np.allclose(w,np.repeat(1./6,6))
 free=(w>.05+1e-10)&(w<.35-1e-10);assert np.ptp((k*w)[free])<1e-25
 assert np.allclose(w,liq.bounded_inverse(k*1e12),atol=1e-12)

def test_zero_proxies_allocate_without_epsilon():
 assert np.allclose(liq.bounded_inverse(np.zeros(6)),np.repeat(1./6,6))
 w=liq.bounded_inverse([0,0,0,1,2,3]);assert np.allclose(w[3:],.05) and np.allclose(w[:3],.85/3)
 with pytest.raises(EvidenceError):liq.bounded_inverse([0,-1,1,2,3,4])

def test_original_scientific_activity_and_four_gates_ast_identical():
 old=ast.parse((R/'tools/aer_development_evaluation.py').read_text(encoding='utf-8'));new=ast.parse((C/'multi_control_evaluation.py').read_text(encoding='utf-8'))
 def assignments(tree,name):return [ast.dump(n,include_attributes=False) for n in ast.walk(tree) if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id==name for t in n.targets)]
 for name in ('activity','target_passed','gates','implementation','feasibility','passed','scenarios','identities'):assert assignments(old,name)==assignments(new,name),name
 for name in ('target_activity','required_sleeve_feasibility','required_sleeve_participation'):
  a=next(n for n in old.body if isinstance(n,ast.FunctionDef) and n.name==name);b=next(n for n in new.body if isinstance(n,ast.FunctionDef) and n.name==name);assert ast.dump(a,include_attributes=False)==ast.dump(b,include_attributes=False)

def test_additional_controls_stay_frozen_and_missing_provider_rejected(monkeypatch):
 mandate=read_json(R/'artifacts/research-sessions/research-82363f2af56c47d2acab6975598d0ac5/contract.json')
 providers={'deployed':mandate['benchmarks']['deployed'],'information':{'id':'candidate'},'matched':{'id':'primary'},'fixed':{'id':'extra'}}
 plan={'trial_id':'fixture','comparison_protocol':'descriptive_comparison_v1','kind':'diagnostic','stage':'development','candidate':providers['information'],'controls':{k:providers[k] for k in ('matched','fixed')}}
 class Ledger:
  def status(self):return {'state':{'trials':{'fixture':plan}}}
 refs=[{'sha256':file_hash(p)} for p in (C/'multi_control_evaluation.py',Path(m.effectiveness.__code__.co_filename),Path(m.account_pnl.__code__.co_filename))]
 req={'mandate':mandate,'data_refs':refs};monkeypatch.setattr(m,'request_for',lambda *args:req)
 assert m.descriptive_request(Ledger(),R,mandate,providers,plan,'matched')==req
 with pytest.raises(EvidenceError):m.descriptive_request(Ledger(),R,mandate,{k:v for k,v in providers.items() if k!='fixed'},plan,'matched')