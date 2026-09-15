"""Read retained source48 and old A201 identities, without new input qualification."""
from pathlib import Path
import json
import numpy as np
import pandas as pd
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json, write_json, file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger
from aer_household_credit_history import ROOT, OUT as HISTORY, BEFORE, ref


def main():
    s = CentralStore(); l = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT)
    before = l.status(); assert before['sha256'] == BEFORE == read_json(HISTORY/'lane-before.json')['sha256']
    out = HISTORY/'source-inventory'
    if out.exists():
        assert {p.name for p in out.iterdir()} == {'48', 'inventory-before-layout-fix.py', 'layout-inspection-failure.json'}
        assert file_hash(out/'inventory-before-layout-fix.py') == read_json(out/'layout-inspection-failure.json')['captured_code_sha256']
    else: out.mkdir()
    sources = {}; selections = {}; proofs = []
    for number, key in [(48, 'AER-CREDIT-COMMON-SOURCE-48'), (49, 'AER-CREDIT-INVESTMENT-DEVELOPMENT-49')]:
        trial = before['state']['trials'][key]; bundle = trial['outcome']['evidence_refs'][0]
        sources[str(number)] = bundle; m = read_json(s.resolve(bundle['sha256']))['files']
        selected = m if number == 48 else {n: m[n] for n in ['design.json', 'result.json', 'development-review.json', 'target-activity.json']}
        selections[str(number)] = selected
        for name, item in selected.items():
            raw = s.resolve(item['sha256']).read_bytes(); assert len(raw) == item['byte_size']
            target = out/str(number)/name; target.parent.mkdir(parents=True, exist_ok=True)
            if target.exists(): assert target.read_bytes() == raw
            else: target.write_bytes(raw)
            assert file_hash(target) == item['sha256']
            proofs.append({'trial_id': key, 'member': name, 'ref': item, 'destination': target.relative_to(HISTORY).as_posix()})
    q = read_json(out/'48/result.json'); columns = q['source_qualified_fields']
    printed = pd.read_parquet(out/'48/printed_loan_flows.parquet')
    monthly = pd.read_parquet(out/'48/release_based_monthly_changes.parquet')
    assert printed.shape[0] == 63 and monthly.shape[0] == 62 and np.isfinite(monthly[columns].to_numpy(float)).all()
    assert monthly.month.tolist() == [str(x) for x in pd.period_range('2021-04', '2026-05', freq='M')]
    source_proofs = read_json(out/'48/source-proofs.json'); assert len(source_proofs) == 63
    assert {r['observation_month'] for r in source_proofs} == set(printed.month)
    for row in source_proofs: assert file_hash(out/'48'/Path(row['new_raw_file'])) == row['sha256']
    source148 = before['state']['trials']['AER-POWER-MARKET-PREFLIGHT-148']['outcome']['evidence_refs'][0]
    m148 = read_json(s.resolve(source148['sha256']))['files']; target_ref = m148['prepared-base-targets.parquet']
    data = s.resolve(target_ref['sha256']).read_bytes(); (out/'actual-base-dates-source.parquet').write_bytes(data)
    assert file_hash(out/'actual-base-dates-source.parquet') == target_ref['sha256']
    dates = pd.read_parquet(out/'actual-base-dates-source.parquet').formation_date
    dates = pd.DatetimeIndex(pd.to_datetime(dates)); assert len(dates) == 1222
    published = monthly[['month', 'available_at']].copy(); published['available_utc'] = pd.to_datetime(published.available_at).dt.tz_localize('Asia/Shanghai').dt.tz_convert('UTC')
    cuts = pd.DataFrame({'formation_date': dates, 'cutoff': (dates.tz_localize('Asia/Shanghai')+pd.Timedelta(hours=23, minutes=59)).tz_convert('UTC')})
    joined = pd.merge_asof(cuts.sort_values('cutoff'), published.sort_values('available_utc'), left_on='cutoff', right_on='available_utc', direction='backward')
    assert not joined.month.isna().any()
    joined['stored_release_age_days'] = (joined.cutoff-joined.available_utc).dt.total_seconds()/86400
    joined['latest_actual_publication_certified'] = False
    joined.to_parquet(out/'stored-record-calendar-inventory.parquet', index=False)
    old = read_json(out/'49/design.json')['plan']['experiment']; result = read_json(out/'49/result.json')
    assert old == before['state']['trials']['AER-CREDIT-INVESTMENT-DEVELOPMENT-49']['experiment']
    assert result == before['state']['trials']['AER-CREDIT-INVESTMENT-DEVELOPMENT-49']['outcome']['finding']
    summary = {'sources': sources, 'selections': selections, 'references': proofs,
        'source48_originals': 63, 'source48_members_copied': len(selections['48']), 'printed_periods': 63, 'monthly_release_changes': 62,
        'qualified_old_columns': columns, 'old_household_maturity_gaps': q['household_maturity_missing'],
        'first_stored_month': monthly.month.iloc[0], 'last_stored_month': monthly.month.iloc[-1],
        'last_stored_release_at': str(monthly.release_at.iloc[-1]), 'last_stored_available_at': str(monthly.available_at.iloc[-1]),
        'actual_base_start': str(dates.min().date()), 'actual_base_end': str(dates.max().date()), 'actual_formation_dates': 1222,
        'actual_date_source_ref': target_ref, 'actual_market148_ref': source148,
        'last_stored_record_used_days': int(joined.month.eq(monthly.month.iloc[-1]).sum()),
        'last_day_stored_record_age_days': float(joined.stored_release_age_days.iloc[-1]),
        'tail_status': 'Stored monthly panel ends May2026 with June12publication; Base endsJuly16. Carrying May forward does not prove the latest actual announced release was admitted. Need primary June2026 release/timing check before new source-ready design.',
        'old_A201_experiment': old, 'old_A201_outcome_ref': ref(out/'49/result.json'),
        'old_A201_limits': 'Old corporate-long/short/bills three-month mix and fixedhalf control failed allfour developmentpower/MDE gates. Preserve own original Base/capital/sample and common risk-cap design; no new result or repaired claim.',
        'current_full_input_qualified': False, 'new_provider_requests': 0, 'new_accounts': 0, 'candidate_designed': False,
        'limits': 'No household maturity/purpose inference, exact unrevisedmonthlyflow, causal credit shock or June2026publication assertion from a stale stored table. Actual full565market restore/provider preparation required in any new registered input run.'}
    write_json(out/'inventory.json', summary); (out/'inventory-code.py').write_bytes(Path(__file__).read_bytes())
    assert l.status() == before
    print(json.dumps({k: summary[k] for k in ['source48_originals', 'source48_members_copied', 'last_stored_month', 'last_stored_available_at', 'actual_base_end', 'last_stored_record_used_days', 'last_day_stored_record_age_days', 'current_full_input_qualified']}, ensure_ascii=False), flush=True)


if __name__ == '__main__': main()
