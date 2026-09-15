"""Validate the captured Source150 loan tail and the complete actual Base inputs."""
from bisect import bisect_right
from decimal import Decimal
from html import unescape
from pathlib import Path
import json
import re
import shutil

import numpy as np
import pandas as pd
from aer_credit_common_source import COMMON, FIELDS, dependencies, extract_common, monthly_changes
from aer_credit_tail_source import ROOT, OUT, PREP, TRIAL
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json, write_json, file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.lanes import aer_actual


def run():
    s = CentralStore(); l = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT)
    assert l.status()['state']['trials'][TRIAL]['status'] == 'running'
    assert not (OUT/'inputs').exists()
    shutil.copyfile(__file__, OUT/Path(__file__).name)
    pf = read_json(PREP/'preflight.json'); plan = read_json(OUT/'plan.json')
    calls = read_json(OUT/'network-calls.json')['calls']
    assert len(calls) == 4 and all(c.get('finished_at') for c in calls)
    raw_path = OUT/'raw/001/response.body'; raw = raw_path.read_text(encoding='utf-8')
    digest = file_hash(raw_path)
    assert digest == '9ebce7e21c93d92980814be8f754dcc255ebe29dbbdf2531973e09361832c168'
    catalog = (OUT/'raw/000/response.body').read_text(encoding='utf-8')
    assert file_hash(OUT/'raw/000/response.body') == '1834edb81f5cd804ec4efe35046b142102663df0d736835e66290a0b0cf4973e'
    assert '/diaochatongjisi/116219/116225/2026071515025183948/index.html' in catalog
    assert '2026年上半年金融统计数据报告' in raw
    own = re.findall(r'<span[^>]*id="shijian"[^>]*>\s*([^<]+)', raw)
    assert [v.strip() for v in own] == ['2026-07-15 15:00:09']
    release = pd.Timestamp(own[0].strip()); available = max(release, release.normalize()+pd.Timedelta(hours=20))
    # Independent paragraph/sign/unit proof; do not let the earlier TSF section set the loan period.
    paragraphs = [re.sub(r'\s+', '', unescape(re.sub('<[^>]*>', '', p))) for p in re.findall(r'<p\b[^>]*>(.*?)</p>', raw, re.S|re.I)]
    blocks = [p for p in paragraphs if '上半年人民币贷款增加10.72万亿元。分部门看' in p]
    assert len(blocks) == 1
    exact = '上半年人民币贷款增加10.72万亿元。分部门看，住户贷款减少3668亿元，其中，短期贷款减少5881亿元，中长期贷款增加2212亿元；企（事）业单位贷款增加11.13万亿元，其中，短期贷款增加4.59万亿元，中长期贷款增加5.55万亿元，票据融资增加8143亿元；非银行业金融机构贷款减少4223亿元。'
    assert blocks[0] == exact
    independent = dict(zip(FIELDS, [-3668., -5881., 2212., 111300., 45900., 55500., 8143., -4223.]))
    row, _ = extract_common(raw, '2026-06')
    assert {f: row[f] for f in FIELDS} == independent
    assert row['period_kind'] == 'year_to_date' and row['period_start'] == '2026-01' and row['period_end'] == '2026-06'
    row.update(release_at=release, available_at=available, original_sha256=digest, url=calls[-1]['url'])
    write_json(OUT/'new-original-proof.json', {'raw_ref': calls[-1]['body_ref'], 'catalog_ref': calls[-2]['body_ref'],
        'headers_ref': calls[-1]['headers_ref'], 'paragraph': exact, 'printed_fields': independent,
        'period': '2026-01/2026-06', 'units': 'CNY100million', 'own_release_at': release.isoformat()+'+08:00',
        'available_at': available.isoformat()+'+08:00', 'http_last_modified': '2026-07-15T07:02:53Z',
        'http_capture_date': '2026-09-13T05:40:26Z', 'own_create_date': '2026-07-15 15:02:53',
        'own_pub_date': '2026-07-15', 'first_vintage_certified': False,
        'scope': 'Only six common loan fields qualified. Incidental maturities do not repair old gaps. Household total is not mortgage or consumer-purpose credit. Component sums are not forced to equal totals.'})
    proofs = []
    for label, selected in [('source48', pf['source48_selection']), ('market148', pf['market_selection'])]:
        for name, obj in selected.items():
            relative = name.removeprefix('inputs/market131/market127/') if label == 'market148' else name
            source = s.resolve(obj['sha256']); assert source.stat().st_size == obj['byte_size']
            dest = OUT/'inputs'/label/relative; dest.parent.mkdir(parents=True, exist_ok=True); shutil.copyfile(source, dest)
            assert file_hash(dest) == obj['sha256']
            proofs.append({'source': label, 'member': name, 'ref': obj, 'destination': dest.relative_to(OUT).as_posix()})
    write_json(OUT/'input-proofs.json', {'references': proofs, 'all_NAS_hashes_equal': True})
    oldroot = OUT/'inputs/source48'
    printed = pd.read_parquet(oldroot/'printed_loan_flows.parquet')
    oldmonthly = pd.read_parquet(oldroot/'release_based_monthly_changes.parquet')
    assert len(printed) == 63 and len(oldmonthly) == 62
    raw_checks = []
    for p in read_json(oldroot/'source-proofs.json'):
        path = oldroot/p['new_raw_file']; assert file_hash(path) == p['sha256']
        parsed, _ = extract_common(path.read_text(encoding='utf-8'), p['observation_month'])
        stored = printed.loc[printed.month.eq(p['observation_month'])].iloc[0]
        for f in COMMON: assert parsed[f] == stored[f]
        for k in ['period_kind', 'period_start', 'period_end', 'period_label']: assert parsed[k] == stored[k]
        raw_checks.append({'month': p['observation_month'], 'sha256': p['sha256'], 'common_values_equal': 6})
    expanded = pd.concat([printed, pd.DataFrame([row], columns=printed.columns)], ignore_index=True)
    pd.testing.assert_frame_equal(expanded.iloc[:-1].reset_index(drop=True), printed.reset_index(drop=True), check_exact=True)
    converted = monthly_changes(expanded)
    monthly = converted.loc[converted.month.ge('2021-04')].reset_index(drop=True)
    pd.testing.assert_frame_equal(monthly.iloc[:-1].reset_index(drop=True), oldmonthly.reset_index(drop=True), check_exact=True)
    assert len(monthly) == 63 and np.isfinite(monthly[COMMON].to_numpy()).all()
    prior = printed.iloc[-1]
    independent_delta = {f: float(Decimal(str(independent[f]))-Decimal(str(prior[f]))) for f in COMMON}
    assert {f: monthly.iloc[-1][f] for f in COMMON} == independent_delta
    lineage = dependencies(expanded); oldlineage = read_json(oldroot/'monthly-source-lineage.json')
    assert lineage[:-1] == oldlineage
    assert lineage[-1]['monthly_value_source_sha256'] == [prior.original_sha256, digest]
    for record in lineage[1:]:
        consumer = pd.Timestamp(record['original_available_at'])
        for sha in record['monthly_value_source_sha256']:
            assert expanded.loc[expanded.original_sha256.eq(sha), 'available_at'].iloc[0] <= consumer
    missing = monthly.loc[monthly[['household_short', 'household_long']].isna().any(axis=1), 'month'].tolist()
    assert missing == ['2022-04', '2022-06']
    expanded.to_parquet(OUT/'printed_loan_flows.parquet', index=False)
    monthly.to_parquet(OUT/'release_based_monthly_changes.parquet', index=False)
    write_json(OUT/'monthly-source-lineage.json', lineage)
    write_json(OUT/'field-validation.json', {'old_raw_checks': raw_checks, 'old_printed_cells_equal': 378,
        'old_monthly_cells_equal': 372, 'all_old_columns_and_lineage_unchanged': True, 'new_monthly_values': independent_delta,
        'printed_records': 64, 'monthly_records': 63, 'missing_household_maturities': missing,
        'monthly_basis_counts': monthly.basis.value_counts().to_dict(), 'unrevised_monthly_flow_certified': False})
    marketroot = OUT/'inputs/market148'
    oldprefix = str(ROOT/'artifacts/aer-power-market-preflight-v1/inputs/market131/market127')
    newprefix = str(marketroot); replacements = []
    def relocate(v, key=''):
        if isinstance(v, dict): return {k: relocate(x, key+'.'+k) for k, x in v.items()}
        if isinstance(v, list): return [relocate(x, key+f'[{i}]') for i, x in enumerate(v)]
        if isinstance(v, str) and v.startswith(oldprefix):
            new = newprefix+v[len(oldprefix):]; replacements.append({'key': key, 'old': v, 'new': new}); return new
        return v
    config = relocate(pf['market']['actual_relocated_config']); assert config['snapshot_root'].startswith(newprefix)
    mandate = read_json(PREP/'mandate.json')
    prepared = aer_actual.prepare({'config': config, 'workspace': str(ROOT), 'execution': mandate['execution'],
        'constraints': mandate['constraints'], 'window': plan['window']})
    dates = prepared['sessions']; targets = prepared['targets']; codes = list(targets)
    assert len(dates) == 1222 and len(codes) == 44 and prepared['source_preflight']['execution_inputs_ready']
    assert prepared['adapter'].snapshot.identity == pf['market']['snapshot_identity']
    match = [r for r in proofs if r['source'] == 'market148' and r['ref']['sha256'] == 'ac4e613633bf67a9c7c28e893916573c85811e700152d2ba34d5d5401cf65225']
    assert len(match) == 1
    expected = pd.read_parquet(OUT/match[0]['destination']).set_index('formation_date')
    pd.testing.assert_frame_equal(targets.sort_index(axis=1), expected.sort_index(axis=1), check_names=False, check_exact=True)
    library = pd.read_parquet(marketroot/'return-library44.parquet').set_index('trade_date')
    observed = pd.read_parquet(marketroot/'observed-components44.parquet').set_index('trade_date')
    library.index = pd.to_datetime(library.index); observed.index = pd.to_datetime(observed.index)
    assert library.index.equals(dates) and observed.index.equals(dates) and set(library) == set(observed) == set(codes)
    assert np.isfinite(library.iloc[1:].to_numpy()).all()
    quote_checks = []
    for field, frame in prepared['adapter'].quotes.items():
        assert frame.index.equals(dates) and set(frame) == set(codes) and np.isfinite(frame.to_numpy()).all()
        assert (frame.to_numpy() >= 0).all() if field == 'volume' else (frame.to_numpy() > 0).all()
        quote_checks.append({'field': field, 'finite_cells': int(frame.size), 'zero_cells': int((frame == 0).to_numpy().sum())})
    reconstructed = prepared['adapter'].quotes['volume'].reindex(columns=codes).gt(0) & library.reindex(columns=codes).notna()
    pd.testing.assert_frame_equal(reconstructed, observed.reindex(columns=codes), check_names=False, check_exact=True)
    permissions = config['permission_receipts']; assert len(permissions) == 9 and all(r['status'] == 'verified' and r['points'] <= 8000 for r in permissions)
    targets.rename_axis('formation_date').reset_index().to_parquet(OUT/'prepared-base-targets.parquet', index=False)
    write_json(OUT/'market-validation.json', {'actual_relocated_config': config, 'source_preflight': prepared['source_preflight'],
        'snapshot_identity': prepared['adapter'].snapshot.identity, 'market_members_copied': 565,
        'carriers': 44, 'formation_dates': 1222, 'base_target_cells_equal': int(targets.size),
        'component_mask_cells_equal': int(observed.size), 'raw_quote_checks': quote_checks,
        'permission_receipts': permissions, 'replacements': replacements, 'new_accounts': 0})
    # Two separate latest-known selectors, using UTC on both merge sides.
    left = pd.DataFrame({'formation_date': dates.strftime('%Y-%m-%d')})
    left['cutoff'] = pd.to_datetime(left.formation_date+'T23:59:00+08:00', utc=True)
    right = monthly.copy(); right['clock'] = right.available_at.dt.tz_localize('Asia/Shanghai').dt.tz_convert('UTC')
    daily = pd.merge_asof(left, right.sort_values('clock'), left_on='cutoff', right_on='clock', direction='backward')
    clocks = right.clock.tolist(); oldclocks = clocks[:-1]; changed = []
    assert clocks == sorted(clocks) and daily.month.notna().all()
    for i, day in left.iterrows():
        j = bisect_right(clocks, day.cutoff)-1; oldj = bisect_right(oldclocks, day.cutoff)-1
        assert j >= 0 and oldj >= 0 and daily.iloc[i]['month'] == right.iloc[j]['month']
        for f in COMMON: assert daily.iloc[i][f] == right.iloc[j][f]
        assert clocks[j] <= day.cutoff
        if j != oldj:
            changed.append({'formation_date': day.formation_date, 'old_month': right.iloc[oldj]['month'],
                'new_month': right.iloc[j]['month'], 'old_values': {f: float(right.iloc[oldj][f]) for f in COMMON},
                'new_values': {f: float(right.iloc[j][f]) for f in COMMON}})
    assert [r['formation_date'] for r in changed] == ['2026-07-15', '2026-07-16']
    daily.to_parquet(OUT/'daily-common-loan-input.parquet', index=False)
    write_json(OUT/'daily-input-review.json', {'actual_dates_checked': 1222, 'latest_common_values_equal': 7332,
        'changed_tail_dates': changed, 'new_report_eligible_days': 2, 'no_future_dependencies': True,
        'all_monthly_rows_latest_only': True, 'longer_lookback_qualification': False})
    limits = 'Conditional own-publication retained versions, not immutable first vintage. Cross-release YTD differences can contain revisions. Old2022-04/06 household maturities remain absent; total household is not mortgage/consumer purpose. Only latest six common fields admitted, not arbitrary lookbacks, TSF, causal shocks, opening depth, or deployment.'
    qualification = {'source_ready_for_development': True, 'actual_provider_prepare_completed': True,
        'market_members_copied': 565, 'carriers': 44, 'actual_formation_dates': 1222, 'base_target_cells_equal': 53768,
        'common_monthly_values': 378, 'changed_tail_dates': 2, 'immutable_first_vintage_certified': False,
        'deployment_allowed': False, 'candidate_designed': False, 'new_accounts': 0, 'limits': limits}
    write_json(OUT/'input-qualification.json', qualification)
    write_json(OUT/'review.json', {'status': 'inconclusive', 'execution_completed': True, **qualification,
        'observed': 'Captured actualJune2026PBOC original, ownJuly15 15:00:09 and20:00conditional clock. Preserved63old originals/62monthly rows andlineage; admitted6new fields. Full565market actualprepare reproduced53768targets andobservedcells;1222dates agree, July15/16now useJune.',
        'explanation': 'The storedMaytail boundary is resolved by an actuallater primary release andfull actual dependencies. This is source preparation only; no A213 economic rule or candidate return was examined.',
        'memory_application': plan['memory_application'], 'failure_boundary': limits+' PreserveA201powerfailure, I27mortgageloanlevel gap, I194-H01TSF firstrelease gap, oldI95/I124rules andall budgets/exposure.',
        'reopen_condition': 'Only a specific consumed field, clock or dependency error or new primary evidence reopens this completed source scope.',
        'next_action': 'After independent NAS audit, applyhistory57 to assess whether a separately frozen household-balance-sheet mechanism is distinct and supported by these actual inputs before any A213 targets.',
        'candidate_returns': None, 'candidate_full_return': None})
    print(json.dumps({'actual_market_members': 565, 'base_target_cells_equal': 53768, 'loan_dates': 1222, 'changed_tail_dates': changed, 'source_ready': True}), flush=True)


if __name__ == '__main__': run()
