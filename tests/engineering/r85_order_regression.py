"""Check R85 signed candidate/control books and the collector's seven-year weighting."""
import argparse
import json
import os
from pathlib import Path

import pandas as pd

from ops.backtest_service.compare_signed_books import compare_table
from ops.backtest_service.compare_trend_execution_cost import issued_round, account_rows
from ops.backtest_service.publish_trend_round import COHORT_ORDER, SCENARIOS, _weighted_annual_gap
from quant_research.core.evaluation import session_returns
from quant_research_backtest_service.trend_round import common_roles, LIVE_DAILY_SLIPPAGE


R85_DEFINITION = '216a0458db4d82492aec197e672ba399b639b9bed2254eb29d4b2af216913b23'


def review(periods):
    installs = Path(os.environ['LOCALAPPDATA'])/'QuantResearch/BacktestEngineering/releases'
    expected = set(COHORT_ORDER)
    assert set(periods) == expected, 'R85 requires its seven cash starts and its continuous account'
    daily = [{}, {}]
    count = 0
    fill_rows = 0
    peers = None
    for cohort in COHORT_ORDER:
        case = periods[cohort]
        old = issued_round(installs/case['source_release'], case['source_run'], runner='trend_round')
        new = issued_round(installs/case['release'], case['run'], runner='historical')
        assert old[0]['definition_sha256'] == R85_DEFINITION
        assert old[0]['trial_id'] == 'LC-TS85-' + cohort.replace('_', '-')
        for field in ('cohort', 'period', 'controls', 'opening_policy', 'candidates', 'activity',
                      'comparisons', 'trend_attribution', 'trend_attribution_registry_ref', 'stress_reference'):
            assert old[1]['evaluation'][field] == new[1]['evaluation'][field], (cohort,field)
        assert new[1]['evaluation']['cohort'] == cohort
        assert account_rows(old[1], old[2], LIVE_DAILY_SLIPPAGE) == account_rows(new[1], new[2], LIVE_DAILY_SLIPPAGE)
        books = []
        for series, (_, manifest, files) in zip(daily, (old,new)):
            accounts = {}
            series[cohort] = {}
            for row in manifest['accounts']:
                key = row['role'],row['scenario']
                prefix = 'accounts/' + row['computation_id'] + '/'
                tables = {Path(r['path']).name:r for r in row['evidence']
                          if r['path'].startswith(prefix) and r['path'].endswith('.parquet')}
                frame = pd.read_parquet(files[tables['daily_equity.parquet']['path']])
                series[cohort][key] = session_returns(frame,pd.DatetimeIndex(frame.trade_date))
                accounts[key] = tables
            assert len(accounts) == len(manifest['accounts']) == 87
            books.append(accounts)
        assert books[0].keys() == books[1].keys()
        for role in ('candidate_09', 'incumbent'):
            for scenario in SCENARIOS:
                a,b = [roles[role,scenario] for roles in books]
                assert len(a) == 8 and a.keys() == b.keys()
                for name in a:
                    comparison = compare_table(name,a[name],b[name],old[2],new[2],None)
                    assert comparison['status'] in ('same_values','same_signed_bytes'), (cohort,role,scenario,comparison)
                    count += 1
                fill_rows += len(pd.read_parquet(new[2][b['fills.parquet']['path']], columns=['trade_date']))
        definition = json.loads(new[2]['research/strategy_ref.json'].read_bytes())
        matrix = {role: sorted(common_roles(definition) | set(definition['controls'][item]))
                  for item, role in definition['candidates'].items()}
        assert len(matrix) == 9 and 'incumbent' in matrix['candidate_09']
        if peers is None:
            peers = matrix
        assert peers == matrix, (cohort, 'candidate or comparator differs')
    pairs = 0
    for role, comparators in peers.items():
        for peer in comparators:
            for scenario in SCENARIOS:
                a,b = [_weighted_annual_gap(series,role,peer,scenario) for series in daily]
                assert a == b, (item,peer,scenario)
                pairs += 1
    assert count == 384 and fill_rows == 1103 and pairs == 354
    return dict(cohorts=len(periods), accounts=87*len(periods), tables=count, fills=fill_rows, annual_comparisons=pairs)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('runs', type=Path, help='JSON by cohort, each with source_release, source_run, release and run')
    print(json.dumps(review(json.loads(parser.parse_args().runs.read_bytes()))))
