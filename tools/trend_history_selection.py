"""Freeze conservative historical potential rules before observing new returns."""
from collections import Counter, defaultdict
from pathlib import Path
import json

from quant_research.adapters.storage import read_json, write_json
from quant_research.continuity.contracts import require
from trend_history_inventory import ref

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'artifacts/trend-history-capital-v1'


def main():
    target=OUT/'selection-contract.json'
    require(not target.exists(),'selection is frozen; inspect the existing contract')
    inventory=read_json(OUT/'inventory-latest.json');recovery=read_json(OUT/'recovery-latest.json')
    old=Path(inventory['root']);restored=Path(recovery['root'])
    items=read_json(old/'items.json');metrics=read_json(old/'full-metrics.json')
    by_item=defaultdict(dict)
    for metric in metrics:
        if metric['window_id']=='_full':by_item[(metric['run_id'],metric['item_id'])][metric['metric_name']]=metric['metric_value']
    definitions=[]
    for row in read_json(restored/'target-recovery.json'):
        rid=row['run_id'];n=row['round']
        for item in (i for i in items if i['run_id']==rid and i['role']=='candidate'):
            m=by_item[(rid,item['item_id'])]
            require('annual_return' in m,'original annual return must be recovered before selection',item=item['item_id'])
            include=m['annual_return']>0
            documents=[p for p in (old/'documents'/rid).glob('*.envelope.json')
                if p.name in ['summary.json.envelope.json','research_item_contracts.json.envelope.json','execution_contract.json.envelope.json','corrected_reference_contract.json.envelope.json']]
            category='native_derivatives' if n in [11,12,13] else 'native_execution_routing' if n==29 else 'frozen_etf_target_policy'
            definitions.append({'definition_id':item['item_id'],'legacy_run_id':rid,'legacy_round':n,
                'scope':'primary_iter03_41','category':category,'selected':include,
                'selection_reason':'Old native full-account annual return is positive; include conservatively even when original risk/control gates failed.' if include else
                    'Old full-account return is nonpositive and this registration supplies no capital-specific rescue evidence; retain its negative conclusion and source/accounting caveats.',
                'original_metrics':m,'original_item':item,'original_refs':[ref(p) for p in documents],
                'target_documents':row['documents'],'replay_status':'awaiting_native_admission' if include else 'excluded_old_nonpositive'})
    early=[]
    for path in sorted((restored/'documents').glob('*/request.json.envelope.json')):
        summary=path.parent/'analysis_summary.json.envelope.json'
        if not summary.exists():continue
        request=read_json(path)['body'];body=read_json(summary)['body'];m=body.get('key_metrics') or {}
        if not request.get('backtest_strategy') or 'annual_return_pct' not in m:continue
        rid=path.parent.name;strategy=request['backtest_strategy']
        control=strategy=='equal_weight_hold';include=m['annual_return_pct']>0 and not control
        pool=path.parent/'linked_pool_run.json.envelope.json'
        pool_body=read_json(pool)['body'] if pool.exists() else {}
        symbols=[r['ts_code'] for r in pool_body.get('instrument_rows',[]) if r.get('ts_code')]
        linked=path.parent/('linked_family_mix_run.json.envelope.json' if strategy=='family_mix_portfolio' else 'linked_backtest_run.json.envelope.json')
        linked_body=read_json(linked)['body'] if linked.exists() else {}
        entry={'definition_id':'EARLY-'+rid,'legacy_run_id':rid,'legacy_round':None,
            'scope':'early_unclassified','category':'early_equity_proxy_or_pool_backtest','selected':include,
            'selection_reason':'Positive old reported return; capital/portfolio contract must be verified because pooled averages and equity proxies are not an executable100000-CNY account.' if include else
                'Benchmark only.' if control else 'Old reported return is nonpositive; no retained capital-rescue evidence.',
            'original_metrics':m,'original_request':request,'symbols':symbols,
            'reported_curve_coverage':linked_body.get('mix_curve_coverage'),
            'original_refs':[ref(p) for p in [path,summary,pool,linked] if p.exists()],
            'replay_status':'awaiting_native_portfolio_contract' if include else 'benchmark_only' if control else 'excluded_old_nonpositive'}
        definitions.append(entry);early.append(entry)
    published=read_json(old/'published-trend-memory.json')
    for row in published['decisions']:
        definitions.append({'definition_id':row['item_id'],'legacy_run_id':'second-pass-v1','legacy_round':42,
            'scope':'native_framework_iter42','category':'native_framework_feature_policy','selected':True,
            'selection_reason':'Original minimum-commission and integer-lot exposure was material; explicitly include all15 under the capital-sensitivity exception, while retaining their closed mechanisms.',
            'original_decision':row,'original_refs':[ref(old/'published-trend-memory.json')],
            'replay_status':'awaiting_source_horizon_and_execution_admission'})
    ids=[d['definition_id'] for d in definitions];require(len(ids)==len(set(ids)),'duplicate definition identity')
    counts=dict(Counter(d['scope'] for d in definitions if d['selected']))
    contract={'schema':'trend_historical_capital_selection.v1','authorization_ref':ref(ROOT/'docs/trend-history-capital-requirement.md'),
        'inventory_refs':[inventory['bundle'],recovery['bundle']],
        'selection_observations':'Only previously archived native/proxy results viewed; no new100000-CNY historical candidate returns have been calculated.',
        'rule':'Include every positive-return primary native definition, every positive-return early non-benchmark definition, and all15 iter42 definitions with documented minimum-commission/lot friction. Preserve exact duplicates as aliases after source/target equality is proved; no correlation-based deduplication. Source or accounting gaps remain selected and unresolved.',
        'initial_cash':100000.,'initial_positions':{},'cohorts':read_json(ROOT/'artifacts/trend-continuous-v1/base-recovery/base_contract.json')['windows'],
        'variants':['normal','cost','delay'],'normal_cost':'3bps commission/minimum5CNY and5bps slippage; declare any native-execution exception explicitly.',
        'old_execution_policy':'Preserve original formation schedule, source symbol order, order sizing clock and minimum ticket where the native contract defines them. Correct official corporate actions and unavailable-bar execution; disclose these source/accounting differences separately from capital.',
        'coverage_policy':'Attempt all17 cohorts. A missing frozen target/input horizon must be extended with exact original formulas and qualified source inputs or recorded as an explicit per-definition/per-cohort source block. No extrapolated indefinite holdings or inherited balances.',
        'comparisons':['actual daily deployed policy at100000CNY','cash','frozen parent where applicable','available original mechanism controls'],
        'judgment':'Original return/risk/stress/control thresholds retained; all results and missing checks are reported. Capital retest cannot remove old mechanism failures or create prospective evidence.',
        'deduplication':'Only exact policy, source, calendar, capital, execution and initialization equality permits one computation with multiple named aliases.',
        'selected_counts':counts,'selected_total':sum(counts.values()),'all_definition_rows':len(definitions),
        'definitions':definitions,'existing100000_reference':read_json(ROOT/'artifacts/trend-capital-v1/cohort-validation-latest.json')['bundle'],
        'history_complete':False,'unknown_history':'Unregistered/unclassified attempts outside recovered registries remain unknown; this campaign cannot establish completeness for absent history.',
        'independent_mechanisms_added':0,'future_confirmations_added':0,'deployment_allowed':False,
        'selection_code_ref':ref(__file__)}
    write_json(target,contract)
    print(json.dumps({'selected_counts':counts,'selected_total':sum(counts.values()),'all_definition_rows':len(definitions),'contract_ref':ref(target)}),flush=True)


if __name__=='__main__':main()
