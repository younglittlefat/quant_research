"""Review special books, scoped failures and exact parent aliases from NAS."""
from pathlib import Path
import json
import shutil
import zipfile

import pandas as pd

from quant_research.adapters.storage import read_json, write_json
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity.contracts import require, verify_ref
from trend_history_inventory import ref
from trend_funded_packages import load_book
from trend_option_account import audit as option_audit
from trend_routed_account import audit as route_audit

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'artifacts/trend-history-capital-v1'


def main():
    latest=read_json(OUT/'special-batch-latest.json');root=Path(latest['root']);trial=root.parent.name
    ledger=MySQLResearchLedger('trend_following',workspace=ROOT);state=ledger.status()['state']
    require(state['lease'] is None and state['trials'][trial]['status']=='completed','Special batch not complete')
    contract=read_json(verify_ref(latest['contract_ref'],ROOT));workload=read_json(verify_ref(contract['workload_ref'],ROOT))
    rows=read_json(verify_ref(latest['finding']['results_ref'],ROOT));index=read_json(verify_ref(latest['finding']['package_index_ref'],ROOT))
    folder=OUT/'reviews'/trial;require(not folder.exists(),'Special review exists');folder.mkdir(parents=True)
    shutil.copyfile(__file__,folder/Path(__file__).name)
    runtime=read_json(verify_ref(workload['runtime_ref'],ROOT));symbols=workload['original_parent_record']['execution_policy']['symbol_order']
    quotes=pd.read_parquet(verify_ref(runtime['sources']['quotes'],ROOT));quotes=quotes[quotes.source_admitted & quotes.ts_code.isin(symbols)]
    events=[e for e in read_json(verify_ref(runtime['sources']['events'],ROOT)) if e['symbol'] in symbols]
    options=pd.read_parquet(verify_ref(contract['option_quotes_ref'],ROOT));audits=[]
    # Fixed ID order, first and last completed scopes; never select by returns.
    for kind in ['option','routing']:
        entries=sorted((did,v) for did,v in index.items() if v['summary']['kind']==kind)
        chosen=next(((did,v) for did,v in entries if any(
            s.get('roles',{}).get('candidate',{}).get('normal',{}).get('status')=='completed_and_audited'
            for s in v['summary']['cohorts'])),None)
        if chosen is None:continue
        did,value=chosen;nas=ledger.store.resolve(value['archived_package_ref']['sha256'])
        require(ref(nas)['sha256']==value['package_ref']['sha256'],'Special NAS package differs')
        with zipfile.ZipFile(nas) as archive:
            completed=[s for s in value['summary']['cohorts'] if s.get('roles',{}).get('candidate',{}).get('normal',{}).get('status')=='completed_and_audited']
            for scope in {s['cohort']['window_id']:s for s in [completed[0],completed[-1]]}.values():
                cid=scope['cohort']['window_id']
                for role,variants in scope['roles'].items():
                    for variant,record in variants.items():
                        if record['status']!='completed_and_audited':continue
                        tables,entry=load_book(archive,cid,record['book_variant'])
                        checked=option_audit(tables,quotes,events,options) if kind=='option' else route_audit(tables,quotes,events)
                        require({'status':'passed',**checked}==entry['audit'],'Special NAS source audit differs')
                        audits.append(dict(definition_id=did,cohort=cid,role=role,variant=variant,audit=checked,
                            package_ref=value['archived_package_ref']))
    write_json(folder/'independent-nas-audit.json',dict(status='passed',records=audits,accounts=len(audits),
        selection='First available completed definition per kind, first/last completed scopes and every completed path/control in those scopes. Source failures remain visible.'))
    metrics=[];comparisons=[];assets=[];regimes=[];blocked=[];alias_count=0
    with zipfile.ZipFile(verify_ref(contract['old_parent_package_ref'],ROOT)) as parent_archive:
        parent_summary=json.loads(parent_archive.read('summary.json'))
        parent_scopes={s['cohort']['window_id']:s for s in parent_summary['cohorts']}
        for definition in rows:
            did=definition['definition_id'];alias=definition['exact_parent_account_alias']
            for result in definition['cohorts']:
                cid=result['cohort']['window_id']
                for variant in contract['variants']:
                    pair=result['comparisons']['deployed'][variant] if result['comparisons'] is not None else None
                    base=dict(definition_id=did,kind=definition['kind'],window_id=cid,variant=variant,initial_cash=100000.,formal_eligible=False)
                    if pair is None:
                        reason=result.get('reason') or result['variant_block_reasons'][variant]
                        blocked.append(dict(base,reason=reason,category=result.get('variant_block_types',{}).get(variant,'source_blocked')))
                        metrics.append(dict(base,execution_status='blocked',reason=reason,candidate_annual_return=None,fees_cny=None));continue
                    fees=(parent_scopes[cid]['metrics'][variant]['total_fees_cny'] if alias else
                          result['account_summary']['roles']['candidate'][variant]['fees_cny'])
                    metrics.append(dict(base,execution_status='completed_and_audited',**pair['candidate'],
                        base_annual_return=pair['control']['annual_return'],annual_return_gap=pair['annual_return_gap'],fees_cny=fees,
                        normal_four_pass=result['normal_four_pass'],exact_parent_alias=alias))
                    if alias:alias_count+=1
                    for name,values in result['comparisons'].items():
                        p=values.get(variant)
                        comparisons.append(dict(base,control=name,annual_return_gap=p['annual_return_gap'] if p else None,
                            volatility_increment=p['volatility_increment'] if p else None,
                            drawdown_increment=p['drawdown_increment'] if p else None,control_execution_complete=p is not None))
                if result['comparisons'] is None or result['comparisons']['deployed']['normal'] is None:continue
                if alias:
                    attr=json.loads(parent_archive.read(parent_scopes[cid]['attribution_file']))
                    years=json.loads(parent_archive.read(cid+'/calendar-year-attribution.json'))
                else:
                    detail=result['account_summary']['roles']['candidate']['normal'];attr=detail['attribution'];years=detail['calendar_year_attribution']
                for symbol,pnl in attr['pnl_cny'].items():
                    assets.append(dict(definition_id=did,window_id=cid,symbol=symbol,pnl_cny=pnl,
                        fees_cny=attr['fees_cny'].get(symbol,0.),average_nav_weight=attr['average_nav_weight'].get(symbol,0.)))
                regimes.append(dict(definition_id=did,window_id=cid,calendar_year_attribution=years,zero_derivative_increment=alias,
                    largest_positive_asset_pnl=sorted(attr['pnl_cny'].items(),key=lambda item:item[1],reverse=True)[:3],
                    total_pnl_cny=sum(attr['pnl_cny'].values())))
    require(len(rows)==57 and len(metrics)==57*17*3 and alias_count==1665,'Special scope coverage differs')
    for name,values in [('cohort-metrics',metrics),('control-comparisons',comparisons),('asset-attribution',assets),('blocked-paths',blocked)]:
        pd.DataFrame(values).to_csv(folder/(name+'.csv'),index=False,encoding='utf-8')
    write_json(folder/'calendar-year-attribution.json',regimes)
    summary=dict(definitions=57,required_candidate_paths=len(metrics),completed_candidate_paths=len(metrics)-len(blocked),
        blocked_candidate_paths=len(blocked),exact_parent_alias_paths=alias_count,
        newly_executed_accounts=latest['finding']['newly_executed_accounts'],nas_sample_accounts=len(audits),formal_eligible=0,
        results_ref=latest['finding']['results_ref'],review_code_ref=ref(folder/Path(__file__).name),boundary=contract['boundary'])
    write_json(folder/'summary.json',summary)
    reflection=dict(trial_id=trial,observed=json.dumps(summary),
        explanation='All37 original futures overlays request zero integer contracts in the15 old cohorts; exact parent books carry their actual ETF returns and fees. Option/routing books use shared cash and preserve per-path source or execution-model failures. Missing recent derivative chains remain N/A.',
        next_action='Complete the678-definition result/evidence index, archive remaining preparation and verify retrieval from another working directory.',
        memory_application='No zero-return proxy, pure-capital causal claim, mechanism superiority or formal promotion. Optional extra controls remain unexecuted under the scope-convergence decision.',
        failure_boundary='Numerical failures, zero-lot feasibility, source gaps, unsupported delivery/locking and funding execution blocks remain separate.',
        asset_attribution=dict(ref=ref(folder/'asset-attribution.csv')),regime_attribution=dict(ref=ref(folder/'calendar-year-attribution.json')),
        bad_windows=dict(ref=ref(folder/'cohort-metrics.csv'),blocked_ref=ref(folder/'blocked-paths.csv')),
        concentration=dict(ref=ref(folder/'calendar-year-attribution.json')),information_clock=contract['boundary'],
        control_findings=dict(ref=ref(folder/'control-comparisons.csv'),boundary='Incomplete controls remain unverified; no formal promotion.'),
        learning_refs=[ref(folder/n) for n in ['summary.json','cohort-metrics.csv','control-comparisons.csv','blocked-paths.csv','independent-nas-audit.json']])
    write_json(folder/'reflection.json',reflection);bundle=ledger.store.freeze_tree(folder);ledger.reflect(read_json(folder/'reflection.json'))
    report=ROOT/'reports/trend-history-capital-v1/special-review.json';write_json(report,summary)
    obj=ledger.store.stage_object(report);obj['sources']=['quant-research:'+report.relative_to(ROOT).as_posix()];ledger.store.register_objects([obj])
    write_json(OUT/'special-reviewed-latest.json',dict(trial_id=trial,summary=summary,bundle=bundle,review_ref=ref(folder/'summary.json')))
    print(json.dumps(summary),flush=True)


if __name__=='__main__':main()
