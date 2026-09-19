"""Read-only economic review of the sealed round4 trial, then task delivery."""
from pathlib import Path
import argparse
import json
import pandas as pd

from quant_research.adapters.storage import RunStore, read_json, write_json
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity.contracts import verify_ref, require
from quant_research.continuity.session import reference, session_scope, record_delivery, close_session
from quant_research.core.evaluation import metrics, paired_metrics
from trend_review import attribute

ROOT=Path(__file__).resolve().parents[1]
RUN='research-86ca5b1d72634cc3b567c7958e6806ef'
TRIAL='TREND-BOND-INCLUSIVE-55'
OUT=ROOT/'artifacts/round4-trend'
REPORT=ROOT/'reports'/RUN


def analyze():
    ledger=MySQLResearchLedger('trend_following',workspace=ROOT)
    trial=ledger.status()['state']['trials'][TRIAL]
    require(trial['status']=='completed','Need completed fixed evaluation')
    path=verify_ref(trial['evaluation_ref'],ROOT); result=read_json(path)
    books=read_json(path.parent/'accounts.json')['accounts']; store=RunStore(path.parent)
    tables={role:store.load_account(r['account_id'],r['identity'],required=True)[0] for role,r in books.items()}
    daily={role:t['daily_equity'].set_index('trade_date').daily_return for role,t in tables.items()}
    rows=[]
    for role,t in tables.items():
        rows.append({'role':role,**metrics(daily[role]),'fills':len(t['fills']),
            'filled_orders':int(t['fills'].status.eq('filled').sum()) if 'status' in t['fills'] else len(t['fills']),
            'fees_cny':float(t['fills'].cost.sum()),'initial_cash':float(t['execution_contract'].iloc[0].initial_cash),
            'account_ref':books[role]})
    attributes,pnl=attribute(tables['candidate:normal'])
    years=[]
    for year in sorted(set(pd.to_datetime(daily['candidate:normal'].index).year)):
        mask=pd.to_datetime(daily['candidate:normal'].index).year==year
        years.append({'year':int(year),'sessions':int(mask.sum()),
            'base':paired_metrics(daily['candidate:normal'][mask],daily['deployed:normal'][mask]),
            'no_trend':paired_metrics(daily['candidate:normal'][mask],daily['control:no_trend:normal'][mask]),
            'parent7':paired_metrics(daily['candidate:normal'][mask],daily['control:parent7:normal'][mask]),
            'pnl_by_asset_cny':pnl[mask].sum().to_dict()})
    worst=[]
    for i in range(0,len(daily['candidate:normal'])-125,20):
        c=daily['candidate:normal'].iloc[i:i+126];b=daily['deployed:normal'].iloc[i:i+126]
        worst.append({'start':str(c.index[0]),'end':str(c.index[-1]),**paired_metrics(c,b)})
    worst=sorted(worst,key=lambda x:x['annual_return_gap'])[:5]
    bonds={}
    for symbol in ['511010.SH','511260.SH']:
        t=tables['candidate:normal'];f=t['fills'];p=t['positions'];tg=t['targets']
        bonds[symbol]={'orders':int(f.ts_code.eq(symbol).sum()),
            'position_days':int(((p.ts_code==symbol)&(p.market_value>0)).sum()),
            'positive_target_rows':int(((tg.ts_code==symbol)&(tg.target_weight>0)).sum()),
            'pnl_cny':attributes['pnl_cny'].get(symbol,0.),'fees_cny':attributes['fees_cny'].get(symbol,0.)}
    review={'trial_id':TRIAL,'parent_mechanism':trial['direction_id'],'classification':'variant',
        'status':'completed','fixed_status':result['status'],'evaluation_ref':reference(path),
        'plan_hash':trial['plan_hash'],'artifact_manifest_ref':trial['artifact_manifest_ref'],
        'checks':result['checks'],'qualification':result['qualification'],'metrics':rows,
        'comparisons':result['comparisons'],'asset_attribution':attributes,'calendar_years':years,
        'worst_126_session_windows':worst,'bond_execution':bonds,
        'new_independent_mechanisms':0,'formal_replacements':0,'accounts':len(books),
        'boundary':'Same full-cohort100000-CNY empty-start accounts; deployed books reused only under their verified source/capital/cohort. Year and rolling slices are descriptive, not restarted cohorts or OOS.',
        'scope_audit':{'bond_variant':'completed_fixed_evaluation','parent7':'completed_all_three_paths',
            'no_trend9':'completed_all_three_paths','cash':'completed_all_three_paths','deployed':'same_cohort_original_stateful_books_audited_all_three_paths',
            'source_expansion':'outside_round_scope','parameter_search':'not_triggered_by_frozen_stop_rule',
            'independent_subcohorts':'not_preregistered_in_this_round','future_confirmation':'not_triggered; historical eligibility fails'}}
    write_json(OUT/'review.json',review)
    pd.DataFrame([{k:v for k,v in row.items() if k!='account_ref'} for row in rows]).to_csv(REPORT/'metrics.csv',index=False,encoding='utf-8')
    write_json(REPORT/'evaluation.json',result)
    write_json(REPORT/'review.json',review)
    print(json.dumps({'fixed_status':result['status'],'checks':result['checks'],'qualification':result['qualification'],
        'metrics':[{k:v for k,v in row.items() if k!='account_ref'} for row in rows], 'bond_execution':bonds},ensure_ascii=False,indent=2))


def deliver():
    ledger=MySQLResearchLedger('trend_following',workspace=ROOT)
    r=read_json(OUT/'review.json');result=read_json(REPORT/'evaluation.json')
    fail=[k for k,v in result['checks'].items() if not v]
    reflection={'trial_id':TRIAL,'observed':json.dumps({'fixed_status':r['fixed_status'],'failed_checks':fail,'accounts':r['accounts'],'bonds':r['bond_execution']},ensure_ascii=False),
        'explanation':'Bond-inclusive historical variant completed every registered role/path. Fixed numeric controls and original qualification determine its rejection; source/target counts are not used as power proxies.',
        'next_action':'Close this bounded variant round with no replacement; retain deployed Base. Any further materially distinct mechanism requires new scoped research and data-ready preregistration.',
        'memory_application':'No novelty or OOS claim. The parent7 control preserves prior crossasset lineage; old funding confirmation and defensive overlay failures remain.',
        'failure_boundary':'The reported result applies to this fixed9-asset252/63/20 basket at100000CNY. Historical first-vintage, capacity, future confirmation and shadow remain unqualified.',
        'asset_attribution':{'ref':reference(OUT/'review.json'),'section':'asset_attribution'},
        'regime_attribution':{'ref':reference(OUT/'review.json'),'section':'calendar_years'},
        'bad_windows':{'ref':reference(OUT/'review.json'),'section':'worst_126_session_windows'},
        'concentration':{'ref':reference(OUT/'review.json'),'section':'asset_attribution.max_nav_weight'},
        'information_clock':'Same admitted current-revision historical close observations; no certified first-publication vintage or unseen window.',
        'control_findings':{'ref':reference(OUT/'review.json'),'section':'comparisons'}}
    ledger.reflect(reflection)
    ledger.converge({'direction_id':r['parent_mechanism'],'verdict':'inconclusive',
        'reason':'Fixed evaluator returns blocked_qualification; numeric failures are separately preserved, not transformed into deployment approval.',
        'failure_boundary':reflection['failure_boundary'],
        'reopen_condition':'New user-authorized materially different mechanism or independently justified source/evidence change; unchanged historical window and simple passage of time do not cure power or control failures.',
        'next_action':'Complete this one-round report and archive; retain deployed Base.'})
    ledger.decide({'mode':'paused','reason':'This user-authorized bounded research round completed with no qualified replacement.',
        'next_action':'Read this round and current center before separately authorized future research; stable mainline Base entries remain valid.',
        'resume_condition':'A new user research goal. No automatic prospective confirmation qualification.'})
    record_delivery(ledger,item_id='T45-BOND-INCLUSIVE',classification='variant',status='completed',result_ref=reference(OUT/'review.json'),trial_id=TRIAL)
    write_json(REPORT/'handoff.json',ledger.handoff(compact=True))
    print('Reflection, convergence and task delivery recorded.')


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('action',choices=['analyze','deliver']);globals()[parser.parse_args().action]()
