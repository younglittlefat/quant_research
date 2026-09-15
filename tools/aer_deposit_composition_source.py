"""Admit original deposit-sector flows without equating fiscal deposits to reserves."""
import json
from pathlib import Path
import re
import shutil
import time

import pandas as pd

from aer_credit_composition_source import VALUE, amount
from aer_credit_common_source import dependencies
from aer_pmi_components_source import Page, ref
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json, write_json, file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / 'artifacts/aer-credit-common-source-v1'
OUT = ROOT / 'artifacts/aer-deposit-composition-source-v1'
TRIAL = 'AER-DEPOSIT-COMPOSITION-SOURCE-50'
FIELDS = ['household_deposit', 'corporate_deposit', 'fiscal_deposit', 'nonbank_deposit']


def deposit_period(prefix, month):
    labels = re.findall(r'(\d+月份?|当月|全年|上半年|前三季度|前[一二两三四五六七八九十]+个月|[一二三四]季度)[，,]?人民币存款' + VALUE, prefix)
    assert labels, 'deposit-flow reporting period absent'
    label = labels[-1][0]; number = int(month[-2:])
    if label in ['当月', f'{number}月', f'{number}月份']:
        return 'monthly', number, label
    expected = {'全年': 12, '上半年': 6, '前三季度': 9, '一季度': 3,
                '前两个月': 2, '前三个月': 3, '前四个月': 4, '前五个月': 5,
                '前六个月': 6, '前七个月': 7, '前八个月': 8, '前九个月': 9,
                '前十个月': 10, '前十一个月': 11, '前十二个月': 12}
    assert label in expected and expected[label] == number, 'unrecognized/inconsistent deposit period: ' + label
    return 'year_to_date', 1, label


def extract_deposits(raw, month):
    page = Page(); page.feed(raw); text = re.sub(r'\s+', '', ''.join(page.text))
    rows = []
    for start in re.finditer('住户(?:部门)?存款' + VALUE, text):
        end = re.search('非银行业金融机构存款' + VALUE, text[start.start():])
        assert end, 'nonbank deposit boundary absent'
        block = text[start.start():start.start() + end.end()]
        kind, first, label = deposit_period(text[:start.start()], month)
        rows.append({'month': month, 'period_kind': kind, 'period_start': month[:5] + f'{first:02d}',
            'period_end': month, 'period_label': label,
            'household_deposit': amount(block, r'住户(?:部门)?存款'),
            'corporate_deposit': amount(block, '非金融企业存款'),
            'fiscal_deposit': amount(block, '财政性存款'),
            'nonbank_deposit': amount(block, '非银行业金融机构存款')})
    assert rows and all(r == rows[0] for r in rows), 'missing/conflicting deposit composition'
    return rows[0], text


def monthly_deposit_changes(frame):
    outputs = []; cumulative = None; previous = None
    for row in frame.sort_values('month').to_dict('records'):
        month = pd.Period(row['month'], 'M')
        if previous is None or month != previous + 1 or month.month == 1: cumulative = None
        values = {f: row[f] for f in FIELDS}
        result = {k: row[k] for k in ['month', 'available_at', 'release_at', 'original_sha256']}
        if row['period_kind'] == 'monthly' or month.month == 1:
            result.update(values); result['basis'] = 'printed_monthly'
            if month.month == 1: cumulative = values.copy()
            elif cumulative is not None: cumulative = {f: cumulative[f] + values[f] for f in FIELDS}
        elif cumulative is not None:
            result.update({f: values[f] - cumulative[f] for f in FIELDS})
            result['basis'] = 'current_YTD_minus_previously_available_YTD'; cumulative = values.copy()
        else:
            result.update({f: None for f in FIELDS})
            result['basis'] = 'missing_predecessor_YTD'; cumulative = values.copy()
        result['revision_boundary'] = 'Cross-release difference may include revisions; not an exact unrevised monthly flow.'
        outputs.append(result); previous = month
    return pd.DataFrame(outputs)


def main():
    ledger = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT)
    before = ledger.status()['state']; mandate = ledger.mandate(before)
    assert before['lease'] is None and TRIAL not in before['trials'] and not OUT.exists()
    assert before['used']['trials'] == 49 and mandate['plan_allocation'] == {'engineering': 39, 'research': 13}
    store = CentralStore(); history = store.freeze_tree(ROOT / 'artifacts/aer-history-v16')
    direction = 'pboc-deposit-sector-original-release-source'
    ledger.direction({'direction_id': direction,
        'mechanism': '央行原始月报中财政与其他部门存款增减及其统计口径的来源核验',
        'difference': 'Four newly consumed deposit fields, not loan maturity, aggregate M1/M2, SHIBOR slope or bank-stock deposit-franchise weights. Source only; no candidate selected.',
        'scope': {'assets': mandate['constraints']['assets'], 'holding_sessions': 20, 'max_gross': 1., 'tushare_points': 8000},
        'data_status': 'backfillable', 'first_falsifier': 'Any missing field, unknown original period, future dependency or raw identity mismatch prevents complete source admission.',
        'priority_reason': 'The already archived63 PBOC releases print deposit breakdowns and retain a first-quarter cumulative seed.',
        'memory_query': '财政性存款; fiscal deposit; government cash; deposit; 国库',
        'memory_application': 'Eight live central searches plus retained exact related definitions. No fiscal-only matches do not establish global novelty. Fiscal deposits are broader than PBOC government deposits; no reserve-injection identity.'})
    ledger.decide({'mode': 'focused', 'direction_id': direction, 'reason': 'Finish source and semantic qualification before any economic design.',
                   'next_action': 'Audit63 original releases,62 causal-time changes and four deposit categories.'})
    ledger.plan({'trial_id': TRIAL, 'direction_id': direction, 'kind': 'diagnostic', 'stage': 'source_check',
        'window': {'start': '2021-03-01', 'end': '2026-05-31'},
        'expected': 'Four deposit categories may be complete over62 required monthly changes; original-month content and cumulative revision boundaries remain distinct.',
        'falsifier': 'Absent fields, wrong reporting periods, unavailable predecessors or missing actual publication timestamps.',
        'resources': {'seconds': 600., 'data_calls': 0, 'storage_bytes': 16777216},
        'memory_application': 'Use the one remaining engineering slot in the existing52-plan budget. Preserve all old uses and economic failures; no source work counts as an economic mechanism.',
        'diagnostic_question': 'Can four original deposit-sector flows be completely reconstructed with correctly dated dependencies, without claiming fiscal deposits are bank reserves?',
        'diagnostic_code_ref': ref(__file__),
        'data_refs': [history, ref(SOURCE / 'artifact_bundle.json'), ref(SOURCE / 'source-proofs.json'),
                      ref(ROOT / 'tools/aer_credit_composition_source.py'), ref(ROOT / 'tools/aer_credit_common_source.py'),
                      ref(ROOT / 'tools/aer_pmi_components_source.py')],
        'source_contract': {'printed_releases': 63, 'required_monthly_changes': 62, 'fields': FIELDS,
            'units': 'CNY100million', 'network_calls': 0, 'candidate_returns_forbidden': True,
            'period_rule': 'Printed monthly or current YTD minus chronological available predecessor. No later backfill.',
            'availability': 'Actual original timestamp, floored at publication-date20:00 Asia/Shanghai; original pages captured later.',
            'semantic_boundary': 'Fiscal deposits are aggregate fiscal funds, not identical to PBOC government deposits or reserve injection. Categories need not sum to total deposits.'}})
    token = ledger.claim(TRIAL, owner='primary-agent-deposit-source', lease_seconds=900)['token']
    OUT.mkdir(); started = time.perf_counter(); finished = False
    try:
        records = read_json(SOURCE / 'source-proofs.json')
        assert [r['observation_month'] for r in records] == [str(p) for p in pd.period_range('2021-03', '2026-05', freq='M')]
        rows = []; proofs = []; errors = []
        for record in records:
            month = record['observation_month']
            try:
                source = store.resolve(record['sha256'])
                row, text = extract_deposits(source.read_text(encoding='utf-8'), month)
                stamp = record['release_timestamp_text']; assert stamp and re.sub(r'\s+', '', stamp) in text
                release = pd.Timestamp(stamp); assert release > pd.Period(month, 'M').end_time
                row.update(release_at=release, available_at=max(release, release.normalize() + pd.Timedelta(hours=20)),
                           original_sha256=record['sha256'], url=record['url'])
                dest = OUT / 'raw' / (month + '.html'); dest.parent.mkdir(exist_ok=True)
                shutil.copy2(source, dest); assert file_hash(dest) == record['sha256']
                rows.append(row); proofs.append({**record, 'deposit_raw_file': dest.relative_to(OUT).as_posix()})
            except (AssertionError, ValueError, OSError) as exc:
                errors.append({'month': month, 'error': type(exc).__name__ + ': ' + str(exc)})
        frame = pd.DataFrame(rows); frame.to_parquet(OUT / 'printed_deposit_flows.parquet', index=False)
        monthly = monthly_deposit_changes(frame); monthly = monthly.loc[monthly.month >= '2021-04'].reset_index(drop=True)
        monthly.to_parquet(OUT / 'release_based_monthly_changes.parquet', index=False)
        lineage = dependencies(frame); available = frame.set_index('original_sha256').available_at.to_dict()
        for row in lineage:
            assert all(available[h] <= pd.Timestamp(row['original_available_at']) for h in row['monthly_value_source_sha256'])
        gaps = monthly.loc[monthly[FIELDS].isna().any(axis=1), 'month'].tolist()
        ready = len(frame) == 63 and len(monthly) == 62 and not gaps and not errors
        result = {'status': 'inconclusive' if ready else 'blocked_qualification',
            'source_ready_for_development': ready, 'source_qualified_fields': FIELDS if ready else [],
            'printed_release_months': len(frame), 'monthly_change_rows': len(monthly), 'errors': errors,
            'missing_monthly_changes': gaps, 'period_counts': frame.period_kind.value_counts().to_dict(),
            'monthly_basis_counts': monthly.basis.value_counts().to_dict(), 'source_dependencies_verified': True,
            'new_market_calls': 0, 'candidate_designed': False, 'candidate_returns': None,
            'panel_ref': ref(OUT / 'release_based_monthly_changes.parquet'),
            'limitations': ['Fiscal deposits are not a one-for-one PBOC reserve injection or direct fiscal expenditure.',
                'Sector categories do not exhaust total deposits; no accounting residual forced to zero.',
                'Cumulative differences may include revisions; later-captured pages do not certify contemporaneous acquisition.',
                'No causal shock, economic strategy or payoff evidence has been identified.'],
            'next_action': 'Assess an economically distinct, falsifiable question under these source semantics before spending a research slot.'}
        write_json(OUT / 'result.json', result); write_json(OUT / 'source-proofs.json', proofs)
        write_json(OUT / 'monthly-source-lineage.json', lineage); shutil.copy2(__file__, OUT / Path(__file__).name)
        bundle = store.freeze_tree(OUT)
        ledger.finish(token, outcome={'finding': result, 'evidence_refs': [bundle]},
            usage={'seconds': time.perf_counter() - started, 'data_calls': 0,
                   'storage_bytes': sum(p.stat().st_size for p in OUT.rglob('*') if p.is_file())},
            reflection={'observed': f'Original deposit source{len(frame)}/63, monthly rows{len(monthly)}/62,ready={ready}.',
                'explanation': 'Original deposit-specific reporting period and prior-source dependencies determine each monthly change. Fiscal-bank-reserve equivalence is explicitly not claimed.',
                'memory_application': 'Retain A201 loans, I95/I124 aggregate money, I135 bank franchise and A196-01 SHIBOR findings; new deposit source is not itself new alpha.',
                'failure_boundary': '; '.join(result['limitations']), 'next_action': result['next_action']})
        finished = True
        ledger.converge({'direction_id': direction, 'verdict': 'inconclusive', 'reason': 'Deposit source audit completed without trading design.',
            'failure_boundary': 'Source availability does not establish a tradeable economic effect.',
            'reopen_condition': 'Specific source defect or newly identified original field evidence.', 'next_action': result['next_action']})
        write_json(ROOT / 'reports/aer-deposit-composition-source.json', {'result': result, 'evidence_ref': bundle, 'handoff': ledger.handoff(compact=True)})
        print(json.dumps(result, ensure_ascii=False))
    except Exception as exc:
        if not finished: ledger.fail(token, kind='implementation', reason=type(exc).__name__ + ': ' + str(exc))
        raise


if __name__ == '__main__':
    main()
