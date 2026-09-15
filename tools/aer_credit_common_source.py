"""Qualify six common loan fields while preserving missing household maturities."""
from copy import deepcopy
import json
from pathlib import Path
import re
import shutil
import time

import pandas as pd

from aer_credit_composition_source import (FIELDS, SOURCE, VALUE, amount, extract_loans,
                                            flow_period, monthly_changes)
from aer_pmi_components_source import Page, ref
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json, write_json, file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'artifacts/aer-credit-common-source-v1'
TRIAL = 'AER-CREDIT-COMMON-SOURCE-48'
COMMON = ['household_total', 'corporate_total', 'corporate_short',
          'corporate_long', 'corporate_bills', 'nonbank']
ARCHIVE_MANIFEST = SOURCE.parent / 'r01_official_full_archive_manifest.json'


def extract_common(raw, month):
    if month != '2022-04':
        return extract_loans(raw, month)
    page = Page(); page.feed(raw); text = re.sub(r'\s+', '', ''.join(page.text))
    household = re.search('住户贷款' + VALUE, text)
    assert household, 'household total absent'
    split = re.search(r'企[（(]事[）)]业单位贷款', text[household.start():])
    assert split, 'corporate boundary absent'
    split = household.start() + split.start()
    end = re.search('非银行业金融机构贷款' + VALUE, text[split:])
    assert end, 'nonbank boundary absent'
    h, c = text[household.start():split], text[split:split + end.end()]
    assert all(term in h for term in ['住房贷款', '消费贷款', '经营贷款']), 'unexpected alternative household schema'
    assert '短期贷款' not in h and '中长期贷款' not in h, 'household maturity schema unexpectedly present'
    kind, start, label = flow_period(text[:household.start()], month)
    row = {'month': month, 'period_kind': kind, 'period_start': month[:5] + f'{start:02d}',
           'period_end': month, 'period_label': label, 'household_total': amount(h, '住户贷款'),
           'household_short': None, 'household_long': None,
           'corporate_total': amount(c, r'企[（(]事[）)]业单位贷款'),
           'corporate_short': amount(c, '短期贷款'), 'corporate_long': amount(c, '中长期贷款'),
           'corporate_bills': amount(c, '票据融资'), 'nonbank': amount(c, '非银行业金融机构贷款')}
    return row, text


def dependencies(frame):
    cumulative = []; previous = None; lineage = []
    for row in frame.sort_values('month').to_dict('records'):
        month = pd.Period(row['month'], 'M'); digest = row['original_sha256']
        if previous is None or month != previous + 1 or month.month == 1:
            cumulative = []
        if row['period_kind'] == 'monthly' or month.month == 1:
            deps = [digest]
            if month.month == 1: cumulative = [digest]
            elif cumulative: cumulative.append(digest)
        else:
            deps = [*cumulative, digest] if cumulative else []
            cumulative = [digest]
        lineage.append({'month': str(month), 'monthly_value_source_sha256': deps,
                        'original_available_at': str(row['available_at'])})
        previous = month
    return lineage


def main():
    ledger = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT)
    before = ledger.status()['state']; m = deepcopy(ledger.mandate(before))
    assert before['lease'] is None and TRIAL not in before['trials'] and not OUT.exists()
    assert m['plan_allocation'] == {'engineering': 37, 'research': 11}
    m['plan_allocation'] = {'engineering': 38, 'research': 10}
    ledger.revise({'mandate': m,
        'reason': 'Transfer the final unused research slot to original-quarter/common-field source qualification. Total48, all old consumption and scientific gates unchanged; next economic work needs a separately justified bounded continuation.',
        'authorization_ref': ref(ROOT / 'docs/adaptive-etf-data-ready-continuation.md')})
    revised = ledger.status()['state']
    for key in ['used', 'trials', 'exposures', 'confirmations', 'rounds']:
        assert before[key] == revised[key], key
    diagnosis = ref(ROOT / 'artifacts/aer-credit-source-gap-review-v1/artifact_bundle.json')
    direction = 'pboc-common-loan-flows-source-extension'
    ledger.direction({'direction_id': direction,
        'mechanism': '央行已捕获原始发布中住户及企业信贷分项、月度与累计口径的来源核验',
        'difference': 'Prospective six-common-field source scope plus retained2021Q1 predecessor. Original47 eight-field requirement remains unfulfilled; housing/purpose fields never substitute for household maturities.',
        'scope': {'assets': m['constraints']['assets'], 'holding_sessions': 20, 'max_gross': 1., 'tushare_points': 8000},
        'data_status': 'backfillable', 'first_falsifier': 'Any of the six common fields, its reporting period or chronological predecessor is not established from original bytes.',
        'priority_reason': 'The exact original2021Q1 source was found and2022-04 publishes all six common fields; no new network request is needed.',
        'memory_query': '中长期贷款; credit impulse',
        'memory_application': 'Same source investigation, explicitly reopened on new raw-quarter evidence and narrower pre-design field scope. No economic test, source claim for missing household maturities or budget reset.',
        'reopening': {'reason': 'Resolve specific47 gaps using a retained original-quarter page and common field extraction while keeping original missing fields explicit.',
                      'evidence_refs': [diagnosis, ref(ROOT / 'artifacts/aer-credit-composition-source-v1/artifact_bundle.json'), ref(ARCHIVE_MANIFEST)]}})
    ledger.decide({'mode': 'focused', 'direction_id': direction,
        'reason': 'Verify original common-field chronology before any strategy design.',
        'next_action': 'Use2021Q1 as cumulative seed, keep2022-04 household maturities missing, audit every derived value dependency.'})
    ledger.plan({'trial_id': TRIAL, 'direction_id': direction, 'kind': 'diagnostic', 'stage': 'source_check',
        'window': {'start': '2021-03-01', 'end': '2026-05-31'},
        'expected': 'A63-release panel may support62 monthly release-based changes for the six common fields. It will not repair absent2022-04 household maturity data.',
        'falsifier': 'Missing common fields, unresolved cumulative predecessor, wrong timestamp or future source dependency prevents source readiness.',
        'resources': {'seconds': 600., 'data_calls': 0, 'storage_bytes': 16777216},
        'memory_application': 'Retain47 failure and its8-field contract; this is a related source extension before outcome selection, not another independent mechanism.',
        'diagnostic_question': 'Are all six common loan flows and their causal-time monthly changes complete from April2021 to May2026?',
        'diagnostic_code_ref': ref(__file__),
        'data_refs': [diagnosis, ref(ARCHIVE_MANIFEST), ref(SOURCE / 'documents.json'),
                      ref(ROOT / 'tools/aer_credit_composition_source.py'), ref(ROOT / 'tools/aer_pmi_components_source.py')],
        'source_contract': {'printed_release_months': 63, 'required_monthly_changes': 62,
            'required_fields': COMMON, 'unqualified_fields': ['household_short', 'household_long'],
            'units': 'CNY100million', 'network_calls': 0, 'candidate_returns_forbidden': True,
            'period_rule': 'Retain source monthly/YTD period; chronological YTD difference includes possible revisions and is never labelled exact unrevised monthly flow.',
            'vintage_rule': 'Use only source pages available by current release; no later retrospective repair of a previous signal input.'}})
    token = ledger.claim(TRIAL, owner='primary-agent-credit-common-source', lease_seconds=900)['token']
    OUT.mkdir(); started = time.perf_counter(); finished = False
    try:
        records = [r for r in read_json(SOURCE / 'documents.json')['rows'] if r['series_id'] == 'm2_yoy']
        archive = read_json(ARCHIVE_MANIFEST)
        assert isinstance(archive, dict)
        archive_rows = archive['documents']
        seed = [r for r in archive_rows if r.get('series_id') == 'm2_yoy' and r.get('observation_month') == '2021-03']
        assert len(seed) == 1; records = seed + records
        assert [r['observation_month'] for r in records] == [str(x) for x in pd.period_range('2021-03', '2026-05', freq='M')]
        rows = []; proofs = []; errors = []
        for record in records:
            month = record['observation_month']
            try:
                source = Path(record['path']); assert file_hash(source) == record['sha256'], 'raw hash mismatch'
                row, text = extract_common(source.read_text(encoding='utf-8'), month)
                timestamp = record['release_timestamp_text']; assert timestamp
                release = pd.Timestamp(timestamp)
                assert re.sub(r'\s+', '', timestamp) in text, 'original timestamp absent'
                assert release > pd.Period(month, 'M').end_time
                if 'initial_value' in record:
                    values = re.findall(r'广义货币[（(]M2[）)]余额[^%]+?同比增长([0-9.]+)%', text)
                    assert values and all(float(x) == float(record['initial_value']) for x in values)
                row.update(release_at=release, available_at=max(release, release.normalize() + pd.Timedelta(hours=20)),
                           original_sha256=record['sha256'], url=record['url'])
                dest = OUT / 'raw' / (month + '.html'); dest.parent.mkdir(exist_ok=True)
                shutil.copy2(source, dest); assert file_hash(dest) == record['sha256']
                rows.append(row); proofs.append({**record, 'new_raw_file': dest.relative_to(OUT).as_posix()})
            except (AssertionError, ValueError, OSError) as exc:
                errors.append({'month': month, 'error': type(exc).__name__ + ': ' + str(exc)})
        frame = pd.DataFrame(rows, columns=['month', 'period_kind', 'period_start', 'period_end', 'period_label',
                                         *FIELDS, 'release_at', 'available_at', 'original_sha256', 'url'])
        frame.to_parquet(OUT / 'printed_loan_flows.parquet', index=False)
        monthly = monthly_changes(frame)
        monthly = monthly.loc[monthly.month >= '2021-04'].reset_index(drop=True)
        monthly.to_parquet(OUT / 'release_based_monthly_changes.parquet', index=False)
        lineage = dependencies(frame)
        available = frame.set_index('original_sha256').available_at.to_dict()
        for row in lineage:
            assert all(available[h] <= pd.Timestamp(row['original_available_at']) for h in row['monthly_value_source_sha256']), 'future dependency'
        missing = monthly.loc[monthly[COMMON].isna().any(axis=1), 'month'].tolist()
        unqualified = {field: monthly.loc[monthly[field].isna(), 'month'].tolist() for field in ['household_short', 'household_long']}
        ready = len(frame) == 63 and len(monthly) == 62 and not errors and not missing
        result = {'status': 'inconclusive' if ready else 'blocked_qualification',
            'source_ready_for_development': ready, 'source_qualified_fields': COMMON,
            'source_identity': 'release-based changes in six printed common loan components, including possible cumulative-source revisions',
            'original_eight_field_source_complete': False, 'household_maturity_missing': unqualified,
            'printed_release_months': len(frame), 'monthly_change_rows': len(monthly),
            'errors': errors, 'common_field_missing_months': missing,
            'period_counts': frame.period_kind.value_counts().to_dict(),
            'monthly_basis_counts': monthly.basis.value_counts().to_dict(),
            'source_dependencies_verified': True, 'new_market_calls': 0,
            'candidate_designed': False, 'candidate_returns': None,
            'panel_ref': ref(OUT / 'release_based_monthly_changes.parquet'),
            'limitations': ['No exact unrevised monthly-flow or contemporaneous2021-capture certification.',
                '2022-04 household purpose categories are not maturity categories;2022-06 maturity changes inherit that missing input.',
                'This does not qualify total social financing, identify a causal credit shock, or demonstrate a profitable trading mechanism.'],
            'next_action': 'Review a distinct economic question using only the six admitted fields; register any further budget in the same ledger before a new trial.'}
        write_json(OUT / 'result.json', result); write_json(OUT / 'source-proofs.json', proofs)
        write_json(OUT / 'monthly-source-lineage.json', lineage)
        write_json(OUT / 'allocation-preservation.json', {'used_before': before['used'], 'used_after_revision': revised['used'], 'allocation': m['plan_allocation']})
        shutil.copy2(__file__, OUT / Path(__file__).name)
        store = CentralStore(); bundle = store.freeze_tree(OUT)
        ledger.finish(token, outcome={'finding': result, 'evidence_refs': [bundle]},
            usage={'seconds': time.perf_counter() - started, 'data_calls': 0,
                   'storage_bytes': sum(p.stat().st_size for p in OUT.rglob('*') if p.is_file())},
            reflection={'observed': f'Common fields ready={ready}; original8-field qualification remains incomplete.',
                'explanation': 'The retained first-quarter original seeds YTD normalization and exact2022-04 extraction recovers common fields without inventing household maturities.',
                'memory_application': 'Preserve47 source boundary and original failed8-field admission; no return evidence or new economic mechanism has been claimed.',
                'failure_boundary': '; '.join(result['limitations']), 'next_action': result['next_action']})
        finished = True
        ledger.converge({'direction_id': direction, 'verdict': 'inconclusive', 'reason': 'Source-only common-field extension complete; economic relevance untested.',
            'failure_boundary': 'Missing household maturity fields and revision limits remain; no payoff evidence.',
            'reopen_condition': 'Specific newly identified source defect or extra original field evidence.', 'next_action': result['next_action']})
        write_json(ROOT / 'reports/aer-credit-common-source.json', {'result': result, 'evidence_ref': bundle, 'handoff': ledger.handoff(compact=True)})
        print(json.dumps(result, ensure_ascii=False))
    except Exception as exc:
        if not finished: ledger.fail(token, kind='implementation', reason=type(exc).__name__ + ': ' + str(exc))
        raise


if __name__ == '__main__':
    main()
