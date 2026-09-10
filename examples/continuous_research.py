"""Offline synthetic rehearsal: failed direction -> broad search -> candidate -> wait.

Run with --out in a fresh directory. It never starts a real lane campaign.
"""
import argparse
from copy import deepcopy
from datetime import date, timedelta
from pathlib import Path
import shutil

import numpy as np
import pandas as pd

from quant_research.adapters.storage import file_hash, write_json
from quant_research.continuity.ledger import ResearchLedger
from quant_research.continuity.execution import run_trial
from quant_research.continuity.learning import sync_learning


def rehearse(root):
    root = Path(root).resolve()
    if root.exists(): raise RuntimeError('Use a fresh output directory')
    root.mkdir(parents=True)
    shutil.copy2(Path(__file__).with_name('continuous_provider.py'), root/'provider.py')
    days = pd.bdate_range('2024-01-02', periods=100); x = np.arange(len(days))
    pd.DataFrame({'BASE':10*np.cumprod(1+.0002+.01*np.sin(x)),
        'ALPHA':10*np.cumprod(1+.001+.002*np.sin(x)), 'RISK':10*np.cumprod(1+.003+.06*np.sin(x))},index=days).to_csv(root/'prices.csv')
    provider = {'entrypoint':{'path':'provider.py','sha256':file_hash(root/'provider.py')},
        'function':'prepare','config':{'instrument':'BASE'},'dependencies':[]}
    mandate = {'lane':'trend_following','objective':'Synthetic continuity rehearsal, not alpha research',
        'purpose':'engineering_fixture','target':'research_champion','benchmarks':{'research_champion':provider},
        'qualification':{**deepcopy(provider),'function':'qualify','config':{}},
        'constraints':{'assets':['ETF'],'holding_sessions':[1,100],'max_gross':1.,'tushare_points':8000},
        'execution':{'initial_cash':50000.,'cost_multiple':1.,'stress_cost_multiple':4.,
            'delay_sessions':1,'stress_delay_sessions':2,'description':'synthetic whole-lot ETF replay'},
        'criteria':{'min_annual_return_gap':.01,'min_sharpe_gap':.1,'max_volatility_increment':0.,
            'max_drawdown_increment':0.,'min_stress_return_gap':0.},
        'statistics':{'block_sessions':5,'bootstrap_draws':200,'min_sessions':30,'max_confirmations':2,'alpha':.05},
        'budget':{'trials':5,'attempts':8,'seconds':300,'data_calls':0,'storage_bytes':50000000},
        'history_note':'Published decisions imported; historical inventory remains incomplete'}
    write_json(root/'mandate.json',mandate)
    ledger = ResearchLedger(root/'ledger.sqlite',workspace=root);ledger.create(mandate)
    outcomes = []
    for direction_id,instrument in [('wide-risk','RISK'),('different-mechanism','ALPHA')]:
        d = {'direction_id':direction_id,'mechanism':'synthetic '+instrument+' mechanism',
            'difference':'different economic explanation, not a new window',
            'scope':{'assets':['ETF'],'holding_sessions':20,'max_gross':1.,'tushare_points':5000},
            'data_status':'available','first_falsifier':'same risk and friction comparison',
            'priority_reason':'small distinguishing experiment','memory_query':'volatility',
            'memory_application':'preserve old mechanism boundaries and distinguish risk from alpha'}
        write_json(root/(direction_id+'-direction.json'),d);ledger.direction(d)
        ledger.decide({'mode':'focused','direction_id':direction_id,'reason':'test an explicit falsifier','next_action':'plan'})
        trial_id='trial-'+direction_id;round_number=ledger.handoff()['next_round']
        spec={'item_id':trial_id,'lane':'trend_following','round_number':round_number,'mechanism':d['mechanism'],
            'hypothesis':'useful net return under fixed risk','falsifier':'risk or costs explain improvement',
            'formula':'synthetic '+instrument,'formula_key':'trend_following:fixture:'+instrument,'sources':['fixture'],
            'timing':'prior decision next open','universe':'synthetic ETF','comparison':'frozen fixture Base',
            'historical_delta':'engineering fixture only','holding_sessions':20,'minimum_effect':.01,
            'max_volatility_increment':0.,'max_drawdown_increment':0.,'evidence_stage':'exploratory'}
        trial={'trial_id':trial_id,'direction_id':direction_id,'kind':'replay',
            'window':{'start':str(days[0].date()),'end':str(days[-1].date())},
            'expected':'return improvement without risk increase','falsifier':spec['falsifier'],
            'resources':{'seconds':60,'data_calls':0,'storage_bytes':10000000},
            'memory_application':d['memory_application'],'data_refs':[{'path':'prices.csv','sha256':file_hash(root/'prices.csv')}],
            'candidate':{**deepcopy(provider),'config':{'instrument':instrument}},'experiment':spec,
            'prediction_criteria':[{'metric':'volatility_increment','operator':'<=','threshold':0.}]}
        write_json(root/(trial_id+'.json'),trial);ledger.plan(trial);sync_learning(ledger,trial_id)
        result=run_trial(ledger,trial_id,owner='fixture-rehearsal');outcome=result['outcome']
        assert outcome['status']==('not_better' if instrument=='RISK' else 'promising')
        learning=sync_learning(ledger,trial_id)
        ledger.reflect({'trial_id':trial_id,'observed':outcome['status'],
            'explanation':'risk enlarged' if instrument=='RISK' else 'fixed exploratory checks passed; future confirmation absent',
            'next_action':'expand' if instrument=='RISK' else 'freeze future confirmation',
            'failure_boundary':'synthetic instrument only; not a universal mechanism claim',
            'memory_application':'retain failure and select a different mechanism'})
        convergence={'direction_id':direction_id,'verdict':'negative' if instrument=='RISK' else 'positive',
            'reason':'fixed evidence and economic reflection','failure_boundary':'synthetic scope only',
            'reopen_condition':'new mechanism or protected future evidence','next_action':'broad search' if instrument=='RISK' else 'confirmation'}
        if instrument=='ALPHA':convergence['candidate_trial']=trial_id
        ledger.converge(convergence)
        outcomes.append({'trial_id':trial_id,'outcome':outcome['status'],'failed_checks':[k for k,v in outcome['checks'].items() if not v],
            'learning_status':next(c['status'] for c in learning['claims'] if c['claim_id']==learning['claim_id'])})
    contract={'columns':['BASE','ALPHA','RISK'],'source':'synthetic fixture; never eligible for real-market qualification'}
    write_json(root/'data-contract.json',contract)
    future=pd.bdate_range(date.today()+timedelta(days=3),periods=100)
    confirmation={**deepcopy(trial),'trial_id':'confirm-fixture','kind':'confirmation','data_refs':[],
        'window':{'start':str(future[0].date()),'end':str(future[-1].date())},
        'data_contract_ref':{'path':'data-contract.json','sha256':file_hash(root/'data-contract.json')},
        'experiment':{**spec,'item_id':'confirm-fixture','round_number':ledger.handoff()['next_round'],'evidence_stage':'confirmatory'}}
    write_json(root/'confirmation.json',confirmation);ledger.plan(confirmation)
    assert ResearchLedger(ledger.path,workspace=root).handoff()['mode']=='waiting_observation'
    result={'purpose':'engineering_fixture','outcomes':outcomes,'handoff':ledger.handoff(),
        'real_lane_trials_started':0,'deployment_allowed':False,'ledger_sha256':file_hash(ledger.path)}
    write_json(root/'rehearsal.json',result)
    return result


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--out',type=Path,required=True);args=p.parse_args()
    result=rehearse(args.out)
    print('Engineering rehearsal:', [o['outcome'] for o in result['outcomes']], result['handoff']['mode'])
