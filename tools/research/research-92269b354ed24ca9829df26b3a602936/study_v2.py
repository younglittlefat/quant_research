"""FIRE60: frozen bank earnings, balance expansion and pressure-budget actions."""
from pathlib import Path
from datetime import datetime, timezone
import argparse
import hashlib
import importlib.util
import json

import numpy as np
import pandas as pd

from quant_research.adapters.storage import RunStore, read_json, write_json
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity.session import reference, load_session, session_scope
from quant_research.continuity.contracts import verify_ref
from quant_research.continuity.implementation import prepare_check
from quant_research.core.experiment import Experiment
from quant_research.runner import run_campaign

ROOT = Path(__file__).resolve().parents[3]
RUN = 'research-92269b354ed24ca9829df26b3a602936'
OUT = ROOT / 'artifacts/research-sessions' / RUN
REPORT = ROOT / 'reports' / RUN
F55 = ROOT / 'tools/research/research-a2b3ce51afa64d5fb07862f1c71af783/study.py'
FRAME = OUT / 'bank-source-grid-full.parquet'
FRAME_SHA = '225ebd5da696bb42a360c9afde7c0d4cf051236b43d0835ad476e364ec3a9aa1'

def module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    obj = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(obj)
    return obj

f55 = module('fire55_bank_frozen_dependency', F55)
BONDS = f55.BONDS
JOBS = f55.JOBS
MODELS = {
 'nii_expansion': ('净利息盈利扩张', '银行净利息额同比与一般归母利润同比分离', '(NII_t-NII_0)/NII_0; NI growth control, same-bank matched parent and reverse'),
 'fee_change': ('手续费来源改变', '非息手续费变动与净利息和归母利润变动同分母检验', '(Fee_t-Fee_0)/R_0; NII change/R_0 control, NI change/R_0 parent and reverse'),
 'credit_burden_change': ('信用减值侵蚀变化', '减值负担变化与当期低负担、一般利润变化分离', '-(credit loss/Core current-credit loss/Core prior); current burden control, NI growth parent and reverse'),
 'deposit_loan_gap': ('存贷余额增量差', '同资产分母检验存款和贷款账面余额增量差', '[(deposit_t-deposit_0)-(loan_t-loan_0)]/assets_0; deposit-only control, negative-loan parent and reverse'),
 'double_pressure_budget': ('银行盈利双压力资本去向', '固定名单在净利息下滑且减值负担上升时减少银行资本', 'Bank-pool medians NII YoY<0 AND credit burden delta>0: bank 50% to 25%; fixed 50%, fixed 25%, reverse timing controls'),
}
FACTOR = {
 'nii_expansion': {'candidate':'f60_nii_growth','control':'f60_ni_growth','reverse':'f60_nii_growth'},
 'fee_change': {'candidate':'f60_fee_delta_r','control':'f60_nii_delta_r','parent':'f60_ni_delta_r','reverse':'f60_fee_delta_r'},
 'credit_burden_change': {'candidate':'f60_credit_change','control':'f60_low_credit','parent':'f60_ni_growth','reverse':'f60_credit_change'},
 'deposit_loan_gap': {'candidate':'f60_funding_gap','control':'f60_deposit_delta_a','parent':'f60_negative_loan_delta_a','reverse':'f60_funding_gap'},
}

def ledger(): return MySQLResearchLedger('bank_fire_cashflow', workspace=ROOT)

def designs():
    return [Experiment(item_id=f'FIRE60-{i:02}', lane='bank_fire_cashflow', round_number=60,
        mechanism=name, hypothesis=name+'能否在原生提款和风险约束下改善净财富、已付现金或储备风险。',
        falsifier='若同源必要控制/反向/真实Base未见相称风险、收益及提款改善则关闭本实现；已暴露窗口及修订财报不获正式资格。',
        formula=formula+' 60-session formation, native 1m CNY, ten bank names; government ETFs 511010/511260.',
        formula_key='bank_fire_cashflow:fire60:'+key+':v2-necessary-pool',
        sources=('Tushare current-vintage annual income_vip and balancesheet_vip original page hashes',
                 'inherited real equity/ETF quote and settled-action snapshots', 'true native daily deployed Base'),
        timing='Annual max(ann_date,f_ann_date) next session, same fiscal current/prior visible before formation, fiscal age<=550d; current vendor revisions not certified original PIT',
        universe='mainboard banks in the SHA-verified source pair, positive prior denominators and genuine stock/ETF carriers',
        comparison='2022-01-04 to 2025-12-31, 969 sessions, 1m empty start; candidate/control/parent/reverse/true deployed Base; normal, double-cost, T+2, withdrawal and double-cost withdrawal',
        historical_delta=delta+' Original bank-income, funding-family and FIRE49-59 variants reviewed; exposed descriptive cohort only.',
        holding_sessions=60, minimum_effect=.01, max_volatility_increment=0., max_drawdown_increment=0.)
        for i,(key,(name,delta,formula)) in enumerate(MODELS.items(),1)]

def features():
    assert hashlib.sha256(FRAME.read_bytes()).hexdigest()==FRAME_SHA
    f=pd.read_parquet(FRAME)
    assert len(f)==684 and f.formation_date.nunique()==17
    assert f.industry_name.eq('银行').all()
    nii=f.b_int_income-f.b_int_exp
    pnii=f.prior_bank_int_income-f.prior_bank_int_exp
    core=nii+f.b_n_commis_income
    pcore=pnii+f.prior_bank_n_commis_income
    base=(f.bank_liquid & f.bank_recent & f.b_available.le(f.formation_date)
          & f.close_price.gt(0))
    income_pair=(base & f.prior_bank_visible.lt(f.formation_date)
                 & f.b_int_income.notna() & f.b_int_exp.notna()
                 & f.prior_bank_int_income.notna() & f.prior_bank_int_exp.notna())
    ni_pair=(f.b_n_income_attr_p.notna() & f.prior_bank_n_income_attr_p.gt(0))
    # Each action uses only its necessary fields. Roles within the action
    # share the exact same pool; unrelated credit/balance fields drop no names.
    pool01=income_pair & pnii.gt(0) & ni_pair
    pool02=income_pair & ni_pair & f.prior_bank_total_revenue.gt(0) & (
        f.b_n_commis_income.notna() & f.prior_bank_n_commis_income.notna())
    pool03=income_pair & ni_pair & core.gt(0) & pcore.gt(0) & (
        f.b_credit_impa_loss.notna() & f.prior_bank_credit_impa_loss.notna())
    pool04=(base & f.bank_bs_visible.lt(f.formation_date)
         & f.prior_bank_bs_visible.lt(f.formation_date)
         & f.bank_bs_depos.gt(0) & f.prior_bank_bs_depos.gt(0)
         & f.bank_bs_decr_in_disbur.gt(0) & f.prior_bank_bs_decr_in_disbur.gt(0)
         & f.prior_bank_bs_total_assets.gt(0))
    pool05=income_pair & pnii.gt(0) & core.gt(0) & pcore.gt(0) & (
        f.b_credit_impa_loss.notna() & f.prior_bank_credit_impa_loss.notna())
    masks={'nii_expansion':pool01,'fee_change':pool02,
           'credit_burden_change':pool03,'deposit_loan_gap':pool04,
           'double_pressure_budget':pool05}
    f.attrs['pool_masks']=masks
    a=f.prior_bank_bs_total_assets
    f['f60_nii_growth']=((nii-pnii)/pnii).where(pool01|pool05)
    f['f60_ni_growth']=((f.b_n_income_attr_p-f.prior_bank_n_income_attr_p)/f.prior_bank_n_income_attr_p).where(pool01|pool03)
    f['f60_fee_delta_r']=((f.b_n_commis_income-f.prior_bank_n_commis_income)/f.prior_bank_total_revenue).where(pool02)
    f['f60_nii_delta_r']=((nii-pnii)/f.prior_bank_total_revenue).where(pool02)
    f['f60_ni_delta_r']=((f.b_n_income_attr_p-f.prior_bank_n_income_attr_p)/f.prior_bank_total_revenue).where(pool02)
    burden=f.b_credit_impa_loss/core
    pburden=f.prior_bank_credit_impa_loss/pcore
    f['f60_burden_delta']=(burden-pburden).where(pool03|pool05)
    f['f60_credit_change']=(-f.f60_burden_delta).where(pool03)
    f['f60_low_credit']=(-burden).where(pool03)
    dd=f.bank_bs_depos-f.prior_bank_bs_depos
    dl=f.bank_bs_decr_in_disbur-f.prior_bank_bs_decr_in_disbur
    f['f60_funding_gap']=((dd-dl)/a).where(pool04)
    f['f60_deposit_delta_a']=(dd/a).where(pool04)
    f['f60_negative_loan_delta_a']=(-dl/a).where(pool04)
    cols=[c for c in f if c.startswith('f60_')]
    f[cols]=f[cols].replace([np.inf,-np.inf],np.nan)
    for key,mask in masks.items():
        assert mask.groupby(f.formation_date).sum().min()>=20,key
    role_cols={
       'nii_expansion':['f60_nii_growth','f60_ni_growth'],
       'fee_change':['f60_fee_delta_r','f60_nii_delta_r','f60_ni_delta_r'],
       'credit_burden_change':['f60_credit_change','f60_low_credit','f60_ni_growth'],
       'deposit_loan_gap':['f60_funding_gap','f60_deposit_delta_a','f60_negative_loan_delta_a'],
       'double_pressure_budget':['f60_nii_growth','f60_burden_delta']}
    for key,columns in role_cols.items():
        for col in columns:assert f.loc[masks[key],col].notna().all(),(key,col)
    return f

def _choose(pool, factor, reverse=False):
    return pool.sort_values([factor,'ts_code'],ascending=[reverse,True],kind='stable').head(10)

def _matched(pool, chosen):
    x=pd.DataFrame({'size':np.log(pool.circ_mv.astype(float)), 'liquidity':np.log(pool.adv20.astype(float)),
                    'beta':pool.beta120.astype(float)},index=pool.index)
    x=(x-x.mean())/x.std().clip(lower=1e-9)
    used=set(chosen.ts_code);out=[]
    for idx in chosen.index:
        choices=pool.loc[~pool.ts_code.isin(used)]
        assert not choices.empty
        distance=(x.loc[choices.index]-x.loc[idx]).pow(2).sum(axis=1)
        pick=distance.sort_values(kind='stable').index[0]
        out.append(pick);used.add(pool.loc[pick,'ts_code'])
    return pool.loc[out]

def adapter():
    a=f55.FIRERound6(f55.Context(f55.SNAPSHOTS,initial_cash=1e6))
    f=features(); cache={}; states={}
    days=sorted(pd.DatetimeIndex(f.formation_date.unique()))
    assert len(days)==17 and days[0]==pd.Timestamp('2022-01-04')
    def targets(key,direction):
        token=(key,direction)
        if token in cache:return cache[token]
        role={1:'candidate',0:'control',-1:'reverse',2:'parent'}[direction]
        rows=[]; receipts=[];records=[]
        for day in days:
            pool=f[f.formation_date.eq(day)&f.attrs['pool_masks'][key]].copy()
            assert len(pool)>=20,(key,day,len(pool))
            if key=='double_pressure_budget':
                # Four roles share action 05's own credit-pool NII top-ten names.
                chosen=_choose(pool,'f60_nii_growth')
                pressure=bool(pool.f60_nii_growth.median()<0 and pool.f60_burden_delta.median()>0)
                equity=({'candidate':.25 if pressure else .5,
                         'control':.5,'parent':.25,
                         'reverse':.5 if pressure else .25}[role])
            else:
                pressure=None;equity=.5
                if key=='nii_expansion' and role=='parent':
                    chosen=_matched(pool,_choose(pool,'f60_nii_growth'))
                else:
                    factor=FACTOR[key][role]
                    chosen=_choose(pool,factor,reverse=(role=='reverse'))
            assert len(chosen)==10 and chosen.ts_code.nunique()==10
            for r in chosen.itertuples():
                available=max(r.b_available,r.bank_bs_visible,r.prior_bank_visible,r.prior_bank_bs_visible)
                rows.append({'formation_date':day,'ts_code':r.ts_code,
                    'target_weight':equity/10,'available_at':available,'industry':r.industry,
                    'feature':float(getattr(r,FACTOR[key].get(role,'f60_nii_growth'))) if key!='double_pressure_budget' and not(key=='nii_expansion' and role=='parent') else float(r.f60_nii_growth),
                    'beta120':float(r.beta120),'circ_mv':float(r.circ_mv),'adv20':float(r.adv20)})
            bond1=(1-equity)*.7;bond2=(1-equity)*.3
            rows.extend([{'formation_date':day,'ts_code':BONDS[0],'target_weight':bond1,
                          'available_at':day,'industry':'government_fund'},
                         {'formation_date':day,'ts_code':BONDS[1],'target_weight':bond2,
                          'available_at':day,'industry':'government_fund'}])
            receipts.append({'formation_date':day,'source_qualified':len(pool),'selected':10,
                'residual_std':float(pool.f60_nii_growth.std()),
                'source_ann_max':pool.bank_visible.max(),'formation_gross':1.,
                'economic_policy':'formation60'})
            records.append({'date':str(day.date()),'role':role,'bank_codes':chosen.ts_code.tolist(),
                'bank_weight':equity,'government_weights':[bond1,bond2],
                'pressure':pressure,
                'median_nii_growth':float(pool.f60_nii_growth.median()),
                'median_credit_burden_delta':float(pool.f60_burden_delta.median()),
                'pool_count':len(pool)})
        t=pd.DataFrame(rows).sort_values(['formation_date','ts_code']).reset_index(drop=True)
        receipt=pd.DataFrame(receipts)
        details={'receipt':receipt,'decisions':pd.DatetimeIndex(receipt.formation_date),
                 'mode':'formation60','implementation':{'version':2,
                 'signal_start':str(pd.Timestamp(receipt.formation_date.min()).date()),
                 'required_instruments':list(BONDS),'participation':{c:'holding' for c in BONDS}}}
        states[f'{key}:{role}']=records;cache[token]=(t,details)
        return cache[token]
    a.targets=targets;a.keys=list(MODELS);a.specs=designs();a.account_jobs=JOBS
    a.target_directions={'candidate':1,'control':0,'reverse':-1,'parent':2}
    a.source_frame=f;a.state_receipts=states
    a.research_policy={'study_ref':reference(Path(__file__)),
      'plan_ref':reference(REPORT/'plan-v2.md'),'source_frame_ref':reference(FRAME),
      'models':MODELS,'scope':'1m CNY, formation60, exposed bank annual income/balance window'}
    return a

def freeze():
    l=ledger();l._preflight(l.status()['state']);task,_,_=load_session(l)
    assert task['run_id']==RUN and task['round_number']==60
    assert task['previous_completed_run_id']=='research-b5a04c47f3e54551abb98245e3d6d0d1'
    assert task['reference_inheritance']['status']=='inherited'
    names=['bank-income-manifest.json','bank-balance-manifest.json','bank-source-audit.json',
           'bank-pair-audit.json','bank-balance-audit.json','bank-common-pool-audit.json']
    refs=[reference(OUT/n) for n in names]
    refs += [reference(p) for p in sorted(OUT.glob('history-search-*.json'))]
    RunStore(OUT).freeze('designs-v2.json',{'experiments':[e.to_dict() for e in designs()],
      'study_ref':reference(Path(__file__)),'plan_ref':reference(REPORT/'plan-v2.md'),
      'source_frame_ref':reference(FRAME),'dependency_ref':reference(F55),
      'supersedes_preaccount_ref':reference(OUT/'designs.json'),
      'correction_ref':reference(REPORT/'preaccount-pool-correction.md'),
      'source_refs':refs,'target_generation_called':False,'returns_observed':False,
      'stopping_rule':'complete at least five distinct comparisons and review every backtested candidate; target or source failure preserved, not tuned on returns'})
    print('FIRE60 code, plan and source SHA frozen before target generation',flush=True)

def prepare():
    frozen=read_json(OUT/'designs-v2.json')
    for k in ['study_ref','plan_ref','source_frame_ref','dependency_ref',
              'supersedes_preaccount_ref','correction_ref']:
        verify_ref(frozen[k],ROOT)
    for ref in frozen['source_refs']:verify_ref(ref,ROOT)
    a=adapter();l=ledger();mandate=l.mandate(l.status()['state']);proof={}
    try:
        for e,key in zip(a.specs,a.keys):
            pairs={role:a.targets(key,d) for role,d in a.target_directions.items()}
            checks={role:a.preflight(*pair) for role,pair in pairs.items()}
            impl={role:prepare_check(a,*pair,a.evaluation_sessions,mandate['constraints']) for role,pair in pairs.items()}
            wide={role:t.pivot(index='formation_date',columns='ts_code',values='target_weight').fillna(0)
                  for role,(t,_) in pairs.items()}
            diffs={role:int(wide['candidate'].sub(wide[role],fill_value=0).abs().sum(axis=1).gt(1e-8).sum())
                   for role in ('control','parent','reverse')}
            assert min(diffs.values())>0,(e.item_id,diffs)
            states={role:a.state_receipts[f'{key}:{role}'] for role in pairs}
            assert all(len(x)==17 for x in states.values())
            for i,day in enumerate(states['candidate']):
                if key=='double_pressure_budget':
                    assert all(states[r][i]['bank_codes']==day['bank_codes'] for r in states)
                for role in states:
                    assert states[role][i]['pool_count']>=20
                    assert len(states[role][i]['bank_codes'])==10
            if key=='double_pressure_budget':
                budgets={s['bank_weight'] for s in states['candidate']}
                assert budgets=={.25,.5},('pressure budget no actual switching',budgets)
            proof[e.item_id]={'preflight':checks,'implementation':impl,
                  'target_interventions':diffs,'formation_states':states,'returns_observed':False}
            print(e.item_id,diffs,flush=True)
    except Exception as exc:
        write_json(OUT/'target-preflight-failure.json',{'at_utc':datetime.now(timezone.utc).isoformat(),
                   'error':repr(exc),'completed_checks':proof,
                   'design_ref':reference(OUT/'designs-v2.json'),'returns_observed':False})
        raise
    cards={e.item_id:{'classification':'variant' if i in (2,3) else 'new',
        'parent_mechanism':MODELS[key][0],
        'history_refs':[reference(REPORT/'plan.md'),
                        reference(ROOT/'reports/research-b5a04c47f3e54551abb98245e3d6d0d1/README.md')],
        'source_status':'available','coverage':'969 sessions / 17 formation decisions; original pages SHA verified',
        'publication_frequency':'annual income and balance statements; formation60',
        'effective_events':proof[e.item_id]['target_interventions']['control'],
        'effective_event_unit':'formation target difference, not fills or independent power',
        'vintage_status':'conditional','question':e.hypothesis,'decision':'proceed_historical',
        'reason':'formula, code and source frozen before target generation or returns; exposed window',
        'next_step':'native complete comparison and immediate economic review'}
        for i,(e,key) in enumerate(zip(a.specs,a.keys))}
    RunStore(OUT).freeze('target-preflight-v2.json',proof)
    RunStore(OUT).freeze('feasibility-v2.json',cards)
    print('FIRE60 targets/implementation preflight complete without returns',flush=True)

def execute(limit):
    frozen=read_json(OUT/'designs-v2.json')
    verify_ref(frozen['study_ref'],ROOT);verify_ref(frozen['plan_ref'],ROOT)
    a=adapter();l=ledger()
    with session_scope(l):result=run_campaign(a,OUT/'campaign',feasibility=read_json(OUT/'feasibility-v2.json'),limit=limit)
    print('comparisons in call',len(result),flush=True)

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('action',choices=['freeze','prepare','execute']);p.add_argument('--limit',type=int)
    args=p.parse_args()
    execute(args.limit) if args.action=='execute' else globals()[args.action]()
