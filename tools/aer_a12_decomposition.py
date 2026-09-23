"""Preregistered information/risk diagnostic, using actual audited accounts.

The historical A12 parent is retained. These controls do not become independent
economic studies or deployment candidates merely by being replayed.
"""
from copy import deepcopy
from pathlib import Path
import json
import time

import numpy as np
import pandas as pd
from scipy.stats import norm

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import RunStore,read_json,write_json,file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity.execution import prepare,variants
from quant_research.continuity.contracts import runtime_identity
from quant_research.core.evaluation import paired_metrics,block_evidence,holm
from quant_research.core.experiment import canonical_hash
from quant_research.runner import account_identity,execute_account
from aer_cohort_accounts import summarize

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'artifacts/aer-a12-decomposition-v1'


def ref(path):
    return {'path':str(path.resolve()),'sha256':file_hash(path)}


def target_events(a, b, criteria):
    """V2: daily substantive changes, capped by fixed origin/20-session blocks.

    No change in fixed exposure creates another event. Small daily scaling below
    the original threshold is excluded. Exits to zero active exposure do not
    create events. Accepted event starts are at least 20 sessions apart, including
    across block boundaries. Blocks bound counts, not independent power evidence.
    """
    assert a.index.equals(b.index) and a.columns.equals(b.columns)
    active = a-b
    changed = active.sub(active.shift().fillna(0.)).abs().sum(axis=1) > criteria['minimum_weight_gap']
    changed &= active.abs().sum(axis=1) > criteria['minimum_weight_gap']
    events = {}; previous = -20
    for i, day in enumerate(active.index):
        if changed.loc[day] and i-previous >= 20:
            events[day] = i//20; previous = i
    return events


def _event_effectiveness(a, b, ta, tb, criteria):
    events = target_events(ta, tb, criteria)
    def signed_fills(table):
        orders = table['order_ledger']
        if orders.empty:
            return pd.Series(dtype=float, index=pd.MultiIndex.from_arrays([[],[],[]], names=['signal_date','trade_date','ts_code']))
        # The formation identity links delayed execution across block boundaries.
        valid = orders[pd.to_datetime(orders.trade_date) > pd.to_datetime(orders.signal_date)].copy()
        valid['signal_date'] = pd.to_datetime(valid.signal_date)
        return valid.groupby(['signal_date','trade_date','ts_code']).filled_shares.sum()
    delta = signed_fills(a).sub(signed_fills(b), fill_value=0.)
    realized = set(delta[delta.ne(0)].index.get_level_values(0)) if len(delta) else set()
    return len(set(events.values())), len({block for day,block in events.items() if day in realized})


def effectiveness(a,b,ta,tb,criteria):
    """At most one substantive changed allocation event per 20-session block.

    An unchanged persistent active position or daily small scaling churn cannot
    create extra intervention counts. Filled-share differences are required.
    """
    dates=ta.index; active=ta-tb
    checkpoints=dates[::20]
    sampled=active.loc[checkpoints]
    meaningful=sampled.sub(sampled.shift().fillna(0.)).abs().sum(axis=1)>criteria['minimum_weight_gap']
    meaningful &= sampled.abs().sum(axis=1)>criteria['minimum_weight_gap']
    oa=a['order_ledger']; ob=b['order_ledger']
    def fills(frame):
        if not len(frame): return pd.DataFrame(0.,index=dates,columns=ta.columns)
        return frame.pivot_table(index='trade_date',columns='ts_code',values='filled_shares',aggfunc='sum').reindex(index=dates,columns=ta.columns).fillna(0.)
    changed=(fills(oa)-fills(ob)).abs().sum(axis=1)>0
    effective=0
    for i,day in enumerate(checkpoints):
        end=checkpoints[i+1] if i+1<len(checkpoints) else dates[-1]+pd.Timedelta(days=1)
        if meaningful.loc[day] and changed[(changed.index>day)&(changed.index<end)].any(): effective+=1
    definition = criteria.get('activity_definition', 'checkpoints_v1')
    if definition not in ('checkpoints_v1', 'event_blocks_v2'):
        raise ValueError('unknown activity definition')
    interventions = int(meaningful.sum())
    if definition == 'event_blocks_v2':
        interventions, effective = _event_effectiveness(a, b, ta, tb, criteria)
    da=a['daily_equity'].set_index('trade_date'); db=b['daily_equity'].set_index('trade_date')
    excess=da.daily_return-db.daily_return
    evidence={'interventions':interventions,'effective_interventions':effective,
        'active_days':int(excess.abs().gt(criteria['minimum_active_return_gap']).sum()),
        'maximum_weight_gap':float(active.abs().sum(axis=1).max()),
        'maximum_equity_gap':float((da.nav_cny-db.nav_cny).abs().max()/50000.),
        'maximum_active_return_gap':float(excess.abs().max())}
    checks={'interventions':evidence['interventions']>=criteria['minimum_interventions'],
        'effective_interventions':effective>=criteria['minimum_effective_interventions'],
        'active_days':evidence['active_days']>=criteria['minimum_active_days'],
        'equity_gap':evidence['maximum_equity_gap']>criteria['minimum_equity_gap'],
        'weight_gap':evidence['maximum_weight_gap']>criteria['minimum_weight_gap'],
        'return_gap':evidence['maximum_active_return_gap']>criteria['minimum_active_return_gap']}
    n=len(excess)//20
    blocks=excess.iloc[:n*20].to_numpy().reshape(n,20).mean(axis=1)*252
    se=float(blocks.std(ddof=1)/np.sqrt(n)) if n>=3 else None
    z=norm.ppf(1-.05/4)
    evidence['power_planning']={'source':'development smoke only; nonoverlapping 20-session blocks and four planned contrasts',
        'block_count':n,'annualized_standard_error':se,
        'mde_at_80pct_power':float((z+norm.ppf(.8))*se) if se else None,
        'power_for_1pp':float(norm.cdf(.01/se-z)) if se else None,
        'promotion_power_certified':False}
    checks['development_power']=evidence['power_planning']['power_for_1pp'] is not None and evidence['power_planning']['power_for_1pp']>=criteria['target_power']
    checks['development_mde']=evidence['power_planning']['mde_at_80pct_power'] is not None and evidence['power_planning']['mde_at_80pct_power']<=criteria['minimum_meaningful_effect']
    return {'passed':all(checks.values()),'checks':checks,'evidence':evidence}


def main():
    ledger=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT)
    state=ledger.status()['state']; trial_id='AER-A12-INFORMATION-RISK-11'
    assert state['lease'] is None and trial_id not in state['trials'] and not OUT.exists()
    base_result=read_json(ROOT/'artifacts/aer-base-accounts-v2/result.json')
    assert base_result['qualification']['native_ledger_and_source_audit']=='passed'
    base=read_json(ROOT/'artifacts/aer-base-accounts-v2/provider.json')
    m=deepcopy(ledger.mandate(state)); base['config']['execution_codes']=m['constraints']['assets']
    m['criteria']['power_policy']='Development must support 80% design power at frozen 1pp annual MDE before full candidate returns. Historical design estimates are not confirmatory power; future promotion separately needs sufficient evidence.'
    m['benchmarks']={'deployed':base}; m['qualification']={**deepcopy(base),'function':'qualify'}
    m['base_evidence_scope']='Actual deployed current-rule daily prefixes on frozen current vintages. Retrospective comparison admitted after native accounts; historical first-vintage, opening capacity and future confirmation still block deployment qualification.'
    m['requirements_ref']=ref(ROOT/'docs/adaptive-etf-a12-risk-decomposition.md')
    m['history_note']+=' Eight-date exact parity, full physical prefixes and Cohort books completed; old proxy kept as history. A12 information/risk controls remain one historical parent.'
    ledger.revise({'mandate':m,'reason':'Freeze verified actual-current-rule Base for conditional retrospective mechanism diagnosis; no gate, budget or statistics relaxed.',
        'authorization_ref':ref(ROOT/'docs/adaptive-etf-cohort-reconstruction.md')})
    direction='a12-information-risk'
    ledger.direction({'direction_id':direction,'mechanism':'A196-12 historical correlation information versus portfolio risk and holding-path changes',
        'difference':'Original information and formation rule retained; compare actual daily ridge Base plus no-information/reverse at a common ex-ante risk ceiling. Not a new independent alpha mechanism.',
        'scope':{'assets':m['constraints']['assets'],'holding_sessions':20,'max_gross':1.,'tushare_points':8000},
        'data_status':'available','first_falsifier':'No sufficient substantive matched-control interventions, or information advantage disappears under common risk, or actual Base gates fail.',
        'priority_reason':'Required decomposition of the strongest historical lead before promotion or parameter changes.',
        'memory_query':'hedge_diversification','memory_application':'Preserve A196-12 watch limits, U07C risk-exchange explanation and R15 event scarcity; do not tune their known bad windows.'})
    ledger.decide({'mode':'focused','direction_id':direction,'reason':'Base native replay now supports a precisely scoped historical information/risk diagnostic.',
        'next_action':'Run development effectiveness first, then the frozen full-account contrasts only if evaluable.'})
    OUT.mkdir(); write_json(OUT/'mandate.json',m)
    providers={'deployed':base}
    for role,signal,risk in [('information','information','common_cap'),('no_information','no_information','common_cap'),('reverse','reverse','common_cap'),
        ('raw_information','information','uncapped_diagnostic'),('raw_no_information','no_information','uncapped_diagnostic')]:
        p=deepcopy(base); p.update(entrypoint=ref(ROOT/'src/quant_research/lanes/aer_correlation.py'),strategy_id='A196-12/'+role)
        p['config'].update(role=signal,risk_mode=risk); providers[role]=p
    design={'providers':providers,'development':{'start':'2021-07-01','end':'2023-12-29'},'full':{'start':'2021-07-01','end':'2026-07-16'},
        'effectiveness':'Both information versus actual Base and versus no-information must pass development activity and 80% design power at 1pp annual MDE; one changed allocation per 20-session checkpoint at most, plus actual different fills. Failure prohibits full candidate returns.',
        'contrasts':[['information','deployed'],['information','no_information'],['information','reverse'],['raw_information','raw_no_information']],
        'inference':'four prespecified paired contrasts, Holm family; block20/draws5000; all historical/exploratory',
        'risk_budget':'common ceiling <= each raw role and actual Base; no upward scaling or leverage',
        'completion':'diagnostic controls only; no economic quota filled and no deployment replacement claimed'}
    write_json(OUT/'design.json',design)
    ledger.plan({'trial_id':trial_id,'direction_id':direction,'kind':'diagnostic','window':design['full'],
        'expected':'A12 raw advantage may be explained by exposure and persistence; common-risk information may not beat actual Base.',
        'falsifier':'Insufficient real interventions stops formal returns; nonpositive matched-control excess or actual Base return/risk gate failure rejects this conditional upgrade claim.',
        'resources':{'seconds':900.,'data_calls':0,'storage_bytes':100663296},
        'memory_application':'Historical parent and variants remain grouped; prospective and source deficits cannot become negative return judgments.',
        'diagnostic_question':'Does A12 contain incremental allocation information after risk matching to the actual daily Base?',
        'diagnostic_code_ref':ref(Path(__file__)),
        'data_refs':[ref(OUT/'design.json'),ref(ROOT/'docs/adaptive-etf-a12-risk-decomposition.md'),ref(ROOT/'tools/aer_cohort_accounts.py'),ref(ROOT/'tools/closeout.py'),ref(ROOT/'artifacts/aer-base-accounts-v2/artifact_bundle.json')]})
    token=ledger.claim(trial_id,owner='primary-agent',lease_seconds=1000)['token']; started=time.perf_counter()
    try:
        store=RunStore(OUT/'run'); refs={}; prepared={}; tables={}; detail=OUT/'detail'; detail.mkdir()
        def run(role,window_name,variant):
            key=role+':'+window_name+':'+variant
            if key in tables: return tables[key]
            request={'lane':m['lane'],'window':design[window_name],'execution':m['execution'],'constraints':m['constraints'],'experiment':{},'data_refs':[]}
            pk=(role,window_name)
            if pk not in prepared: prepared[pk]=prepare(providers[role],request,ROOT)
            p=prepared[pk]; cost,delay=variants(m['execution'])[variant]
            identity=account_identity(p['adapter'],p['targets'],p['details'],cost=cost,delay=delay,withdrawal=False,computation_files=runtime_identity())
            account=canonical_hash(identity)
            _,refs[key]=execute_account(p['adapter'],store,store,account,identity,p['targets'],p['details'],cost=cost,delay=delay,withdrawal=False)
            t,_=store.load_account(account,identity,required=True)
            # Re-audit through the Base-owned execution engine, not role summaries.
            p['adapter'].audit(t,p['targets'],cost); tables[key]=t
            return t
        smoke={r:run(r,'development','normal') for r in ['deployed','information','no_information']}
        gate={r:effectiveness(smoke['information'],smoke[r],prepared[('information','development')]['targets'],prepared[(r,'development')]['targets'],m['criteria']) for r in ['deployed','no_information']}
        write_json(OUT/'effectiveness.json',gate)
        full_allowed=all(g['passed'] for g in gate.values())
        statistics={}; contrasts={}; inference={}
        if full_allowed:
            for role in providers:
                for variant in variants(m['execution']):
                    t=run(role,'full',variant); key=role+':'+variant
                    statistics[key],_=summarize(t,refs[role+':full:'+variant]['account_id'],detail)
                print(json.dumps({'role_complete':role,'seconds':time.perf_counter()-started}),flush=True)
            pvalues=[]
            for a,b in design['contrasts']:
                key=a+'-'+b; contrasts[key]={}
                for variant in variants(m['execution']):
                    contrasts[key][variant]=paired_metrics(tables[a+':full:'+variant]['daily_equity'],tables[b+':full:'+variant]['daily_equity'])
                x=tables[a+':full:normal']['daily_equity'].daily_return-tables[b+':full:normal']['daily_equity'].daily_return
                inference[key]=block_evidence(x.to_numpy(),block=20,draws=5000,seed=731); pvalues.append(inference[key]['one_sided_p'])
            for key,pvalue in zip(inference,holm(pvalues)): inference[key]['holm_four_p']=float(pvalue)
        write_json(OUT/'accounts.json',refs); write_json(OUT/'statistics.json',statistics); write_json(OUT/'contrasts.json',contrasts); write_json(OUT/'inference.json',inference)
        result={'status':'conditional_information_risk_diagnostic' if full_allowed else 'insufficient_effective_sample',
            'full_return_replay_allowed':full_allowed,'effectiveness':gate,'account_count':len(refs),
            'contrasts':contrasts,'inference':inference,'deployment_eligible':False,
            'limitations':['Current-rule current-vintage historical comparison; no historical first-vintage certificate.',
                'Daily ADV and native account arithmetic do not prove historical opening auction depth.',
                'Raw uncapped roles are diagnostics; never admissible upgrades by their returns alone.',
                'No future confirmation, shadow or switching has passed.'],
            'next_action':'Deep review observed information/risk contrasts, record conditional failure boundaries or freeze a warranted next validation; return to broad search if local information claim fails.'}
        write_json(OUT/'result.json',result); bundle=CentralStore().freeze_tree(OUT)
        ledger.finish(token,outcome={'finding':result,'evidence_refs':[bundle]},
            usage={'seconds':time.perf_counter()-started,'data_calls':0,'storage_bytes':sum(p.stat().st_size for p in OUT.rglob('*') if p.is_file())},
            reflection={'observed':f'Development effectiveness passed={full_allowed}; {len(refs)} native accounts. Read fixed account contrasts before selecting next research.',
                'explanation':'Common ex-ante risk, explicit information removal/reversal and fixed fills distinguish information from exposure; historical source and future qualification remain separate.',
                'next_action':result['next_action'],'memory_application':'No new independent hypothesis quota for parameter/control diagnostics; original A196-12 and old R07/R15 limits unchanged.'})
        print(json.dumps({'status':result['status'],'accounts':len(refs),'full_allowed':full_allowed,'seconds':time.perf_counter()-started}),flush=True)
    except Exception as exc:
        ledger.fail(token,kind='accounting',reason=type(exc).__name__+': '+str(exc)); raise


if __name__=='__main__':
    main()
