"""Calculate the frozen diagnostic comparisons from the default service's verified accounts."""
import argparse
from hashlib import sha256
import json
from pathlib import Path

import pandas as pd

from quant_research.core import lookahead_diagnostics as diag
from quant_research.core.live_selection import nomination_decision_v2
from search_score import table


def read(path):
    return json.loads(path.read_bytes())


def receipt_accounts(receipt):
    return {(a['role'],a['scenario']):a for a in receipt['accounts']}


def daily(row):
    frame=table(row,'daily_equity')
    return pd.Series(frame.daily_return.to_numpy(),index=pd.DatetimeIndex(frame.trade_date))


def wealth(row):
    book=table(row,'daily_account').set_index('trade_date')
    flows=table(row,'corporate_actions')
    dividends=flows[flows.kind.eq('dividend_ex')].groupby('trade_date').receivable_delta.sum()
    prices=book.market_value.diff().fillna(book.market_value)-book.signed_fill_notional
    rows=pd.DataFrame(dict(prior_wealth=book.reported_nav.shift().fillna(100000.),ending_wealth=book.reported_nav,
                           price_pnl=prices,etf_distribution=dividends.reindex(book.index,fill_value=0),fees=book.cost))
    return diag.c9_cashflow_conservation(rows)


def holding_spans(row, dates):
    positions=table(row,'positions')
    held=positions[positions.position_after.gt(0)]
    ordinal={d:i for i,d in enumerate(dates)}
    lengths=[]
    still_open=0
    for _,book in held.groupby('ts_code'):
        days=pd.to_datetime(book.trade_date).map(ordinal).sort_values()
        if days.isna().any() or days.duplicated().any():
            raise ValueError('position row has missing or duplicate session')
        for _,span in days.groupby(days.diff().ne(1).cumsum()):
            if span.iloc[-1]==len(dates)-1:
                still_open+=1
            else:
                lengths.append(len(span))
    completed=pd.Series(lengths,dtype=float)
    return dict(closed=len(lengths),open_at_end=still_open,median_sessions=float(completed.median()),
                closed_within_five_share=float(completed.le(5).mean()))


def check_adjudications(root):
    folder=root/'phase2b-service/continuous_2020'
    receipt=read(folder/'verified.json')
    halts={(s,d):mode for s,d,mode in read(root/'phase2b-execution-terms/opening.json')}
    splits=read(root/'split-rights/events.json')['events']
    sample=read(root/'phase2b-studies/continuous_2020-market.json')
    plan=read(root/'phase2b-central/continuous_2020/service-plan.json')
    results={}
    common=sample['sessions']
    for binding in plan['execution']['accounts']:
        if binding['scenario']!='normal':
            continue
        role=binding['role']
        path=folder/'formation'/(role+'-normal-input.json')
        raw=path.read_bytes()
        if sha256(raw).hexdigest()!=binding['input_ref']['sha256']:
            raise ValueError('actual input differs '+role)
        account=json.loads(raw)['account']
        del raw
        symbols=set()
        halted=0
        for day,quotes in account['quotes'].items():
            symbols.update(quotes)
            for s,q in quotes.items():
                expected=halts.get((s,day)) in ('morning','full')
                if q['opening_halt']!=expected or expected and q['observed_open'] is not None:
                    raise ValueError('asymmetric opening status '+str((role,s,day)))
                halted+=expected
        actual={(a['symbol'],a['ex_date'],a['basis']['ratio'],a['basis']['rounding'])
                for a in account['corporate_actions'] if a['kind']=='split'}
        expected={(e['symbol'],e['first_observed_post_record_open'],e['ratio'],e['rounding']) for e in splits
                  if e['symbol'] in symbols and common[0]<=e['first_observed_post_record_open']<=common[-1]}
        if expected!=actual:
            raise ValueError('asymmetric share rights '+role)
        results[role]=dict(opening_halt_quotes=halted,split_terms=len(actual),input_sha256=binding['input_ref']['sha256'])
        del account
    if set(results)!={a['role'] for a in receipt['accounts']}:
        raise ValueError('adjudication omitted a funded role')
    return dict(status='observed',roles=results,source_terms={k:sample[k] for k in
                ('opening','splits','cash','payments','original_cash_bundle','cash_supplement')})


def report(root, complete):
    folder=root/'phase2b-service/continuous_2020'
    dest=root/'phase2b-diagnostics'
    dest.mkdir(exist_ok=True)
    if not (dest/'source-symmetry.json').exists():
        (dest/'source-symmetry.json').write_text(json.dumps(check_adjudications(root)),encoding='utf8')
    symmetry=read(dest/'source-symmetry.json')
    receipt=read(folder/'verified.json')
    accounts=receipt_accounts(receipt)
    metrics=read(folder/'account-checks.json')['metrics']
    scores=read(root/'phase2b-c5/score.json')
    events=read(root/'phase2b-exclusion/declaration.json')['events']
    companion=root/'phase2b-companions'
    if complete:
        def checks(name):
            return read(companion/name/'continuous_2020/service/account-checks.json')['metrics']
        neighborhood,exclusions,live=map(checks,('parameter_neighborhood','event_exclusion','incumbent_extension'))
        incumbent=receipt_accounts(read(companion/'incumbent_extension/continuous_2020/service/verified.json'))
        repeat={}
        core_tables={key+'.parquet' for key in ('daily_account','daily_equity','positions','fills','targets',
                                                'decisions','corporate_actions','execution_contract')}
        for study in ('parameter_neighborhood','event_exclusion'):
            other=receipt_accounts(read(companion/study/'continuous_2020/service/verified.json'))
            duplicate=set(accounts)&set(other)
            if len(duplicate)!=18:
                raise ValueError('missing paired diagnostic accounts: '+study)
            for key in duplicate:
                def hashes(row):
                    return {t['name']:t['sha256'] for t in row['tables'] if t['name'] in core_tables}
                original,copy=hashes(accounts[key]),hashes(other[key])
                if set(original)!=core_tables or original!=copy:
                    raise ValueError(('diagnostic baseline tables differ',study,key))
            repeat[study]=dict(accounts=len(duplicate),identical_tables=len(core_tables)*len(duplicate))
        (dest/'diagnostic-baselines.json').write_text(json.dumps(repeat,indent=2),encoding='utf8')
    output={}
    for role in read(root/'protocol-freeze.json')['candidate_ids']:
        peer=role+'-control'
        same_grid='1' if role.endswith('01') else '5'
        peers=[peer,'Passive-Full-Equal-'+same_grid,'Passive-Top20-Liq-'+same_grid]
        a=daily(accounts[role,'normal'])
        b=daily(accounts[peer,'normal'])
        main=metrics[role+'/normal']
        def stress(other,base):
            return {key:dict(candidate=metrics[role+'/'+s],control=base[other+'/'+s])
                    for key,s in [('cost_2x','cost'),('delay_1d','delay')]}
        checks3=stress(peer,metrics)
        c3=diag.c3_margin_and_stress(a,b,**checks3)
        flags=dict(C2=main['C2'],C3=c3,C4=diag.c4_placebo_comparison(main,{k:metrics[k+'/normal'] for k in peers}),
                   C5=dict(**scores['common'][role],common_end=scores['common_end'],common_sessions=scores['common_sessions'],
                           full_current=scores['full_current_observed'][role]),C6=diag.c6_patch_depth([]),
                   C7=diag.c7_prospective_shrinkage([]),
                   C8=diag.c8_equal_exposure_derisk(b,a,main['mean_gross_exposure'],metrics[peer+'/normal']['mean_gross_exposure']),
                   C9=wealth(accounts[role,'normal']),C10=symmetry)
        if complete:
            neighbor={k:neighborhood[role+'-'+k+'/normal']['calendar_cagr'] for k in ('lower','upper')}
            loss=exclusions[role+'-LOO/normal']
            mean=sum(neighbor.values())/2
            loo=loss['total_return']-metrics[peer+'/normal']['total_return']
            collapse=c3['unrounded_return_margin']>0 and loo<c3['unrounded_return_margin']/2
            flags['C1']=dict(status='flagged' if mean<.25 or collapse else 'observed',event=events[role],
                             neighbors=neighbor,neighbor_mean=mean,loo_calendar_cagr=loss['calendar_cagr'],
                             loo_excess=loo,excess_collapse=collapse)
        diagnosis=diag.summarize_c1_to_c10(flags,start=main['start'],end=main['end'],sessions=main['sessions'])
        live_results={}
        if complete:
            for key in ('family_mix','t43'):
                stress_pair=stress(key,live)
                deployed=diag.c3_margin_and_stress(a,daily(incumbent[key,'normal']),**stress_pair)
                pair_flags=dict(diagnosis,flags=dict(diagnosis['flags'],C3=deployed))
                decision=nomination_decision_v2(main,live[key+'/normal'],stress_checks=stress_pair,
                                               diagnostics_2020=pair_flags,receipt=receipt)
                live_results[key]={k:v for k,v in decision.items() if k!='diagnostic_badges'}
        output[role]=dict(diagnostics=diagnosis,live=live_results)
        if complete:
            output[role]['holdings']=holding_spans(accounts[role,'normal'],a.index)
    (dest/('diagnostics.json' if complete else 'preliminary.json')).write_text(
        json.dumps(output,indent=2,allow_nan=False),encoding='utf8')


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('root',type=Path)
    cli.add_argument('--complete',action='store_true')
    a=cli.parse_args()
    report(a.root,a.complete)
