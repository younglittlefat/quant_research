"""Review every supplemental outcome and source-audit fixed NAS samples."""
from io import BytesIO
from pathlib import Path
from hashlib import sha256
import argparse
import json
import shutil
import zipfile

import pandas as pd

from quant_research.adapters.storage import read_json, write_json
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity.contracts import require, verify_ref
from trend_history_inventory import ref
from trend_account import audit

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT/'artifacts/trend-history-capital-v1'
REPORT = ROOT/'reports/trend-history-capital-v1'


def main(kind):
    latest = read_json(OUT/('batch-'+kind+'-latest.json'))
    root = Path(latest['root']); trial = root.parent.name
    ledger = MySQLResearchLedger('trend_following', workspace=ROOT); state = ledger.status()['state']
    require(state['lease'] is None and state['trials'][trial]['status'] == 'completed', 'Batch not complete')
    contract = read_json(verify_ref(latest['contract_ref'], ROOT))
    rows = read_json(verify_ref(latest['finding']['results_ref'], ROOT))
    index = read_json(verify_ref(latest['finding']['package_index_ref'], ROOT))
    folder = OUT/'reviews'/trial
    require(not folder.exists(), 'Supplement review exists'); folder.mkdir(parents=True)
    shutil.copyfile(__file__,folder/Path(__file__).name)
    runtime = read_json(verify_ref(contract['runtime_ref'], ROOT))
    quotes = pd.read_parquet(verify_ref(runtime['sources']['quotes'], ROOT)); quotes = quotes[quotes.source_admitted]
    events = read_json(verify_ref(runtime['sources']['events'], ROOT)); samples = []
    # Selection depends only on frozen policy hashes and window order.
    for key in sorted(index)[:2]:
        entry = index[key]; nas = ledger.store.resolve(entry['archived_package_ref']['sha256'])
        require(ref(nas)['sha256'] == entry['package_ref']['sha256'], 'NAS policy package differs')
        with zipfile.ZipFile(nas) as archive:
            for cohort in [contract['cohorts'][0], contract['cohorts'][-1]]:
                cid = cohort['window_id']
                names = [n for n in archive.namelist() if n.startswith(cid+'/accounts/') and n.endswith('/manifest.json')]
                require(len(names) == 3, 'NAS sample must contain all paths')
                for name in names:
                    manifest = json.loads(archive.read(name)); tables = {}
                    for table, meta in manifest['tables'].items():
                        raw = archive.read(name.rsplit('/', 1)[0]+'/'+meta['file'])
                        require(sha256(raw).hexdigest() == meta['sha256'], 'NAS table hash differs')
                        tables[table] = pd.read_parquet(BytesIO(raw))
                    cost = float(tables['execution_contract'].iloc[0].cost)
                    symbols = json.loads(tables['execution_contract'].iloc[0].open_target_policy_json)['symbol_order']
                    checked = audit(tables, quotes[quotes.ts_code.isin(symbols)],
                        [e for e in events if e['symbol'] in symbols], cost=cost, initial_cash=100000.)
                    require(checked == manifest['audit'], 'Independent NAS source audit differs')
                    samples.append(dict(policy_hash=key, cohort=cid, account_manifest=name, audit=checked,
                        tables=len(tables), package_ref=entry['archived_package_ref']))
    write_json(folder/'independent-nas-audit.json', dict(status='passed', accounts=len(samples), records=samples))
    metrics, controls, assets, regimes = [], [], [], []
    for row in rows:
        did = row['definition_id']
        with zipfile.ZipFile(verify_ref(row['package_ref'], ROOT)) as archive:
            summary = json.loads(archive.read('summary.json'))
            summaries = {c['cohort']['window_id']:c for c in summary['cohorts']}
            for result in row['cohorts']:
                cid = result['cohort']['window_id']
                for variant in contract['variants']:
                    pair = result['comparisons']['deployed'][variant]
                    metrics.append(dict(definition_id=did, window_id=cid, variant=variant, initial_cash=100000.,
                        **pair['candidate'], base_annual_return=pair['control']['annual_return'],
                        annual_return_gap=pair['annual_return_gap'], volatility_increment=pair['volatility_increment'],
                        drawdown_increment=pair['drawdown_increment'], fees_cny=summaries[cid]['metrics'][variant]['total_fees_cny'],
                        normal_four_pass=result['normal_four_pass'], all_paths_four_criteria_pass=result['all_paths_four_criteria_pass'],
                        all_available_controls_positive=result['all_available_controls_positive'], formal_eligible=False))
                    for name, comparisons in result['comparisons'].items():
                        value = comparisons[variant]
                        controls.append(dict(definition_id=did, window_id=cid, variant=variant, control=name,
                            candidate_annual_return=value['candidate']['annual_return'], control_annual_return=value['control']['annual_return'],
                            annual_return_gap=value['annual_return_gap'], volatility_increment=value['volatility_increment'],
                            drawdown_increment=value['drawdown_increment']))
                if kind == 'recent':
                    attr = json.loads(archive.read(summaries[cid]['attribution_file']))
                    for symbol, pnl in attr['pnl_cny'].items():
                        assets.append(dict(definition_id=did, window_id=cid, symbol=symbol, pnl_cny=pnl,
                            fees_cny=attr['fees_cny'].get(symbol, 0.), average_nav_weight=attr['average_nav_weight'].get(symbol, 0.)))
                    regimes.append(dict(definition_id=did, window_id=cid,
                        calendar_year_attribution=json.loads(archive.read(cid+'/calendar-year-attribution.json'))))
    pd.DataFrame(metrics).to_csv(folder/'cohort-metrics.csv', index=False, encoding='utf-8')
    pd.DataFrame(controls).to_csv(folder/'control-comparisons.csv', index=False, encoding='utf-8')
    if assets:
        pd.DataFrame(assets).to_csv(folder/'asset-attribution.csv', index=False, encoding='utf-8')
        write_json(folder/'calendar-year-attribution.json', regimes)
    normal = [r for r in metrics if r['variant'] == 'normal']
    summary = dict(kind=kind, definitions=len(rows), definition_cohorts=len(normal),
        normal_four_pass=sum(r['normal_four_pass'] for r in normal),
        all_paths_four_criteria_pass=sum(r['all_paths_four_criteria_pass'] for r in normal),
        all_available_controls_positive=sum(r['all_available_controls_positive'] for r in normal),
        comparison_rows=len(controls), newly_executed_accounts=latest['finding']['unique_accounts'],
        reused_old_candidates=kind == 'controls', nas_sample_accounts=len(samples), formal_eligible=0,
        results_ref=latest['finding']['results_ref'], review_code_ref=ref(folder/Path(__file__).name), boundary=contract['boundary'])
    write_json(folder/'summary.json', summary)
    reflection = dict(trial_id=trial, observed=json.dumps(summary, ensure_ascii=False),
        explanation='Actual source-audited funded books preserve cash, shares and costs. Every comparison is reported; positive control gaps do not override original evidence qualifications.',
        next_action='Complete the remaining frozen678-definition result/evidence index and preserve all source blocks.',
        memory_application=contract['boundary'], failure_boundary='No formal replacement; original failures and unavailable control/source chains remain explicit.',
        asset_attribution=dict(ref=ref(folder/'asset-attribution.csv')) if assets else dict(reused_parent_results_ref=contract['control_supplement_of']['results_ref']),
        regime_attribution=dict(ref=ref(folder/'calendar-year-attribution.json')) if regimes else dict(reused_parent_results_ref=contract['control_supplement_of']['results_ref']),
        bad_windows=dict(ref=ref(folder/'cohort-metrics.csv'),failed_definition_cohorts=len(normal)-summary['normal_four_pass']),
        concentration=dict(asset_weights_and_pnl_ref=ref(folder/'asset-attribution.csv')) if assets else dict(reused_parent_results_ref=contract['control_supplement_of']['results_ref']),
        information_clock=contract['boundary'],control_findings=dict(ref=ref(folder/'control-comparisons.csv'),boundary=contract['boundary']),
        learning_refs=[ref(folder/'summary.json'), ref(folder/'cohort-metrics.csv'), ref(folder/'control-comparisons.csv'),
                       ref(folder/'independent-nas-audit.json')])
    write_json(folder/'reflection.json', reflection); bundle = ledger.store.freeze_tree(folder)
    ledger.reflect(read_json(folder/'reflection.json'))
    report = REPORT/(kind+'-review.json'); write_json(report, summary)
    obj = ledger.store.stage_object(report); obj['sources']=['quant-research:'+report.relative_to(ROOT).as_posix()]
    ledger.store.register_objects([obj])
    write_json(OUT/(kind+'-reviewed-latest.json'), dict(trial_id=trial, summary=summary, bundle=bundle, review_ref=ref(folder/'summary.json')))
    print(json.dumps(summary), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(); parser.add_argument('--kind', choices=['recent', 'controls'], required=True)
    main(parser.parse_args().kind)
