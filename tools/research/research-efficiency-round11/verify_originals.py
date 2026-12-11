"""Round11 original-account acceptance; content-hash reads, no replay or research writes."""
from pathlib import Path
import pandas as pd
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json, write_json, file_hash
from quant_research.continuity.account_summary import summarize_account, compare_summaries
from quant_research.core.experiment import canonical_hash

ROOT=Path(__file__).resolve().parents[3]
OUT=ROOT/'artifacts/research-efficiency-round11'
store=CentralStore()


def inspect(lane, run_id, selected, roles):
    body, revision=store.get('research_session',lane+'/'+run_id)
    spec=next(c for c in body['comparisons'] if selected in (c.get('trial_id'),c.get('item_id')))
    references={}
    for delivery in body['deliveries']:
        if delivery.get('economic_review_ref'):
            review=read_json(store.resolve(delivery['economic_review_ref']['sha256']))
            references.update({ref['path']:ref for ref in review.get('account_refs',[])})
    first=roles[0];start=spec['accounts'][first]['identity'].get('implementation_check',{}).get('declaration',{}).get('signal_start')
    summaries={}; originals=[]
    for role in roles:
        account=spec['accounts'][role];suffix=account['account_id']+'/manifest.json'
        ref=next(v for k,v in references.items() if k.replace('\\','/').endswith(suffix))
        manifest=read_json(store.resolve(ref['sha256']))
        assert manifest['identity']==account['identity']
        tables={name:pd.read_parquet(store.resolve(info['sha256'])) for name,info in manifest['tables'].items()}
        summaries[role]=summarize_account(tables,account['identity'],signal_start=start)
        originals.append({'role':role,'account_id':account['account_id'],'manifest_ref':ref,'table_count':len(tables)})
    value={'lane':lane,'run_id':run_id,'selected':selected,'session_revision':revision,'summaries':summaries,'originals':originals}
    path=OUT/(selected+'-original-summary.json');write_json(path,value)
    store.archive_evidence([{'path':str(path),'sha256':file_hash(path)}],ROOT)
    return value,{'path':str(path),'sha256':file_hash(path)}


def main():
    a, ar=inspect('adaptive_etf_rotation','research-b6082933c3a34069906a2dc5988c3ced',
        'AER221-DOWNSIDE_BUDGET-DEVELOPMENT',['information:normal','matched:normal','deployed:normal'])
    p=a['summaries']['information:normal']['periods']
    # Exact equity instruments in the frozen original correction; unknown asset classes remain unknown in the summary.
    equity={'159915.SZ','159919.SZ','510300.SH','513100.SH','513500.SH'}
    vals={period:sum(row['mean_asset_weights'].get(code,0.) for code in equity) for period,row in p.items()}
    assert abs(vals['full_cohort']-.01821)<.00001 and abs(vals['new_rule']-.00759)<.00001,vals
    b, br=inspect('adaptive_etf_rotation','research-b6082933c3a34069906a2dc5988c3ced',
        'AER221-CALENDAR_ALLOCATION-DEVELOPMENT',['information:normal','matched:normal','deployed:normal'])
    cash={role:s['periods']['full_cohort']['mean_cash_weight'] for role,s in b['summaries'].items()}
    assert abs(cash['information:normal']-.15882)<.00001 and abs(cash['matched:normal']-.35232)<.00001,cash
    c, cr=inspect('bank_fire_cashflow','research-f48dd1bfd38549578a63e1fe48607831',
        'FIRE45-05',['candidate','control','base:candidate','candidate_withdrawal'])
    delta=compare_summaries(c['summaries']['candidate'],c['summaries']['control'])['full_cohort']['asset_pnl_gaps_cny']
    total=sum(delta.values());top=max(delta,key=delta.get)
    assert top=='600113.SH' and delta[top]>total>0,(top,delta[top],total)
    withdrawal=c['summaries']['candidate_withdrawal']['periods']['full_cohort']
    assert abs(withdrawal['native_flow_totals']['withdrawal_cny']-164864.32)<.02
    report={'status':'passed','account_replays':0,'original_account_count':10,'evidence_refs':[ar,br,cr],
        'AER01':{'equity_instruments':sorted(equity),'equity_mean_weights':vals,
                 'periods':{key:{k:row[k] for k in ('start','end','sessions')} for key,row in p.items()}},
        'AER05':{'mean_cash_weights':cash},
        'FIRE45_05':{'largest_positive_increment_instrument':top,'increment_cny':delta[top],'total_increment_cny':total,
            'withdrawal_cny':withdrawal['native_flow_totals']['withdrawal_cny'],
            'paid_distribution_cny':withdrawal['native_separate_flows'].get('paid_distribution_cny'),
            'end_balances':withdrawal['native_end_balances']},
        'scope':'Read-only reconstruction; old reviews, account identities, failures and qualification unchanged. Unclassified native assets stay unknown.'}
    path=ROOT/'reports/research-efficiency-round11/original-account-checks.json';write_json(path,report)
    store.archive_evidence([{'path':str(path),'sha256':file_hash(path)}],ROOT)
    print(report)

if __name__=='__main__': main()