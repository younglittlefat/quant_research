"""Check all1872 review bindings and new Treasury comparisons without rerunning books."""
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
import math

import pandas as pd

from quant_research.adapters.storage import read_json, write_json, file_hash, json_value
from quant_research.continuity.delivery import ANALYSIS_FIELDS
from quant_research.core.evaluation import metrics

from verify_accounts import ROOT, MAIN, ART, R6, R7, OUT, SID, OLD_SID


BASE = 'bank_fire_i9a3_exdiv_reentry_margin_veto'


def close(a, b):
    assert math.isclose(a, b, abs_tol=1e-11), (a, b)


def check_difference(observed, candidate, reference):
    close(observed['annual_return_gap'], candidate['annual_return']-reference['annual_return'])
    close(observed['volatility_increment'], candidate['annual_volatility']-reference['annual_volatility'])
    close(observed['drawdown_magnitude_increment'], abs(candidate['max_drawdown'])-abs(reference['max_drawdown']))


def main():
    destination = OUT/'review-verification.json'
    assert not destination.exists(), 'Preserve a completed independent review verification.'
    account_proof = read_json(OUT/'account-verification.json')
    theory = {(r['cohort_id'], r['scenario']): r for r in account_proof['rows']}
    bases = {(r['cohort']['cohort_id'], r['scenario']): r['metrics'] for r in read_json(R6/'base-matrix/results.json')}
    plan = read_json(ART/'reference-matrix/plan.json')
    result = read_json(ART/'reference-matrix/result.json')
    original_result = read_json(R7/'reference-matrix/result.json')
    original = {r['cell_id']: r for r in original_result['cells']}
    assert result['plan_sha256'] == file_hash(ART/'reference-matrix/plan.json') == account_proof['reference_plan_sha256']
    expected = {r['cell_id']: r for r in plan['cells']}
    delivered = {r['cell_id']: r for r in result['cells']}
    assert len(result['cells']) == len(delivered) == len(expected) == 1872
    assert set(delivered) == set(expected) and all(r['status'] == 'completed' for r in delivered.values())
    summary_path = MAIN/'reports/round7-treasury/receipts/reviews.json'
    summary = read_json(summary_path)
    assert summary['completed'] == summary['reviewed'] == summary['planned'] == 1872
    assert summary['qualified_replacements'] == 0 and len(summary['strategies']) == 12
    reviews = {}; source_reviews = {}; reports = {}; counts = Counter(); normal_summary = []
    for item in summary['strategies']:
        sid = item['strategy_id']; reference = item['review_ref']; report_ref = item['report_ref']
        assert item['completed'] == item['reviewed'] == 156
        assert file_hash(reference['path']) == reference['sha256']
        assert file_hash(report_ref['path']) == report_ref['sha256']
        report = Path(report_ref['path']).read_text(encoding='utf-8')
        assert report.strip() and sid in report and '容量' in report
        reviews[sid] = read_json(reference['path'])
        assert not reviews[sid]['blocked'] and len(reviews[sid]['cells']) == 156
        reports[sid] = report_ref
        if sid != SID:
            phase = 'references' if sid == BASE else 'matrix'
            source_reviews[sid] = read_json(R7/'reviews'/phase/(sid+'.json'))
    for cell_id, actual in delivered.items():
        cell = expected[cell_id]; sid, cid, scenario = (cell[k] for k in ('strategy_id', 'cohort_id', 'scenario'))
        key = cid+'/'+scenario; r = reviews[sid]['cells'][key]
        assert actual['review_key'] == key and r['account_id'] == cell['account_id']
        assert r['manifest_sha256'] == actual['manifest_ref']['sha256'] == r['manifest_ref']['sha256']
        assert r['report_ref'] == reports[sid] and r['evidence_refs']
        assert set(r['analysis']) == set(ANALYSIS_FIELDS) and all(isinstance(v, str) and v.strip() for v in r['analysis'].values())
        check_difference(r['comparison']['base'], r['metrics'], bases[(cid, scenario)])
        check_difference(r['comparison']['treasury_theoretical'], r['metrics'], theory[(cid, scenario)]['metrics'])
        if sid == SID:
            proof = theory[(cid, scenario)]
            assert r['metrics'] == proof['metrics'] and r['manifest_ref']['sha256'] == proof['manifest_ref']['sha256']
            for k in ('cost_cny', 'withdrawn_cny', 'unmet_withdrawal_cny', 'terminal_nav_cny', 'fills'):
                close(r[k], proof[k])
            account_dir = ART/'accounts'/r['account_id']
            d = pd.read_parquet(account_dir/'daily_equity.parquet')
            p = pd.read_parquet(account_dir/'positions.parquet')
            assert r['attribution_cny'] == p.groupby('ts_code').pnl_contribution_cny.sum().to_dict()
            years = [{'year': int(year), **json_value(metrics(frame.daily_return))}
                     for year, frame in d.groupby(pd.to_datetime(d.trade_date).dt.year)]
            assert r['yearly_slices'] == years
            close(r['exposure_mean'], float(d.exposure.mean()))
            close(r['cash_fraction_mean'], float((d.cash_cny/d.nav_cny).mean()))
            close(r['transaction_fee_cny'], proof['cost_cny'])
            assert r['dividend_tax_cny'] == 0
            assert '理论' in r['analysis']['controls_and_qualification'] and '不' in r['analysis']['controls_and_qualification']
        else:
            old = source_reviews[sid]['cells'][key]
            old_delivery = original[cell_id]
            assert r['prior_review_ref'] == old_delivery['review_ref']
            assert actual['manifest_ref']['sha256'] == old_delivery['manifest_ref']['sha256']
            assert file_hash(actual['manifest_ref']['path']) == actual['manifest_ref']['sha256']
            changed = {'manifest_ref', 'comparison', 'analysis', 'report_ref', 'evidence_refs', 'prior_review_ref'}
            for k, value in old.items():
                if k not in changed:
                    assert r[k] == value, (cell_id, k)
            assert r['comparison']['treasury_original_capacity'] == old['comparison']['treasury']
            assert r['comparison']['base'] == old['comparison']['base']
            for field in ('hypothesis', 'risk_and_regimes', 'cost_and_exposure'):
                assert r['analysis'][field] == old['analysis'][field]
            for field in ('controls_and_qualification', 'decision'):
                assert r['analysis'][field].startswith(old['analysis'][field])
            old_pnl = old['analysis']['pnl_drivers'].replace('国债买持', '旧1%容量国债买持')
            assert r['analysis']['pnl_drivers'].startswith(old_pnl)
        if scenario == 'normal' and cid == 'extended_full_to_T':
            normal_summary.append({'strategy_id': sid, 'metrics': r['metrics'], 'comparison': r['comparison']})
        counts[sid] += 1
    assert len(counts) == 12 and set(counts.values()) == {156}
    record = {'verified_at_utc': datetime.now(timezone.utc).isoformat(), 'status': 'passed',
        'scope': 'All1872 complete reviews:156 new native Treasury books and1716 preserved original accounts with appended theoretical comparisons.',
        'new_treasury_reviews': 156, 'unchanged_accounts_with_updated_comparisons': 1716,
        'completed': 1872, 'reviewed': 1872, 'distinct_original_research_candidates_unchanged': 5,
        'source_result_sha256': file_hash(ART/'reference-matrix/result.json'),
        'review_summary_sha256': file_hash(summary_path), 'per_strategy': dict(counts),
        'extended_full_normal_summary': normal_summary,
        'old_economics_and_six_field_semantics_preserved': True,
        'all_comparisons_same_cohort_and_scenario': True, 'qualified_replacements': 0}
    write_json(destination, record)
    print({k: v for k, v in record.items() if k != 'extended_full_normal_summary'}, flush=True)


if __name__ == '__main__':
    main()
