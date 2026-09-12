"""Record source108's issuer boundary and independently recover its NAS evidence."""
from copy import deepcopy
from decimal import Decimal
from pathlib import Path
import argparse
import json
import re
import shutil
import subprocess
import numpy as np
import pandas as pd
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json, write_json, file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger
from aer_energy_input import ROOT, OUT, PREP, DISCOVERY, TRIAL, DIRECTION, CODE
from aer_fed_balance_review import project_check
from aer_treasury_calendar_source import ref

AUDIT = ROOT/'artifacts/aer-energy-input-review-v1'
PROJECT = ['AGENTS.md', 'docs/agent-handoff.md', 'docs/development-plan.md',
    'docs/adaptive-etf-energy-input.md', 'tools/aer_energy_input.py',
    'tools/aer_energy_input_market.py', 'tools/aer_energy_input_review.py',
    'reports/aer-energy-input.json', 'reports/aer-energy-input-review.md']


def verify_sources(root):
    pages = read_json(root/'document-pages.json')
    metadata = read_json(root/'document-index.json')
    assert len(metadata) == 6 and sum(r['pages'] for r in metadata) == 348
    for row in metadata:
        assert file_hash(root/row['path']) == row['sha256']
        assert len(pages[row['id']]) == row['pages']
    def compact(name, page):
        return re.sub(r'\s+', '', pages[name][page-1]['text'])
    for name in ['annual2021', 'annual2022', 'annual2024', 'annual2025', 'interim2026']:
        opening = ''.join(compact(name, p) for p in range(1, 7))
        assert '159930' in opening and '中证能源交易型开放式指数证券投资基金' in opening
    for name in ['annual2021', 'annual2022', 'annual2024', 'annual2025']:
        text = compact(name, 9)
        assert '过去三年基金的利润分配情况' in text
        assert '未进行利润分配' in text or '无利润分配' in text
    index = compact('index2022', 3)
    assert all(word in index for word in ['中证能源指数', '800能源', '000928', '399928'])
    assert '2022年4月更新' in compact('index2022', 1)
    assert '本基金本报告期未进行利润分配' in compact('interim2026', 37)
    assert '截至财务报表批准日' in compact('interim2026', 33)
    assert '2026年8月27日' in compact('interim2026', 2)
    assert '送出日期：2026年08月31日' in compact('interim2026', 1)
    contexts = []
    for row in pages['interim2026']:
        text = re.sub(r'\s+', '', row['text'])
        for match in re.finditer('批准', text):
            contexts.append({'page': row['page'], 'context': text[max(0, match.start()-80):match.end()+70]})
    assert contexts == read_json(root/'rights-data-check.json')['interim_approval_contexts']
    assert {r['page'] for r in contexts} == {25, 33, 37, 60}
    daily = pd.read_parquet(root/'source107/provider/00-fund_daily.parquet').sort_values('trade_date').reset_index(drop=True)
    adj = pd.read_parquet(root/'source107/provider/01-fund_adj.parquet').sort_values('trade_date').reset_index(drop=True)
    cal = pd.read_parquet(root/'source107/calendar.parquet')
    days = set(pd.to_datetime(cal.loc[cal.is_open.astype(int).eq(1), 'cal_date']).dt.strftime('%Y%m%d'))
    assert len(daily) == len(adj) == len(days) == 1222
    assert set(daily.trade_date) == set(adj.trade_date) == days
    assert daily.ts_code.eq('159930.SZ').all() and adj.ts_code.eq('159930.SZ').all()
    assert daily.trade_date.equals(adj.trade_date) and not daily.trade_date.duplicated().any()
    assert adj.adj_factor.eq(1).all() and daily.vol.gt(0).all()
    assert np.isfinite(daily[['open', 'high', 'low', 'close', 'pre_close', 'vol', 'amount']].to_numpy()).all()
    for i in range(1, len(daily)):
        assert Decimal(str(daily.close.iloc[i-1])) == Decimal(str(daily.pre_close.iloc[i]))
    assert pd.read_parquet(root/'source107/provider/02-fund_div.parquet').empty
    return {'pdf_count': 6, 'pages': 348, 'raw_sessions': 1222, 'previous_close_seams': 1221,
        'interim_approval_context_pages': [25, 33, 37, 60], 'index_identity_confirmed': True}


def finding():
    assert not (OUT/'rights-review.json').exists() and not (OUT/'review.json').exists()
    checked = verify_sources(OUT)
    visual = read_json(OUT/'visual-render.json')['pages']
    extra = OUT/'visual/annual2022-p40.png'
    visual.append({'id': 'annual2022', 'page': 40, 'png': str(extra.relative_to(OUT)), 'sha256': file_hash(extra)})
    assert len(visual) == 13
    for row in visual:
        assert file_hash(OUT/row['png']) == row['sha256']
    capture = read_json(OUT/'capture.json'); interim = read_json(OUT/'interim-capture.json')
    assert capture['calls'] + interim['calls'] == 6
    assert all(r['status'] == 'received' for r in capture['requests']+interim['requests'])
    claims = [
        {'id': 'annual2021', 'pages': [9, 36], 'finding': '2019—2021三年无利润分配；2021实收基金表无拆分／折算调整。'},
        {'id': 'annual2022', 'pages': [9, 39, 40], 'finding': '2020—2022三年无利润分配；实收基金标题在39页、完整表在40页，无2022拆分／折算调整。'},
        {'id': 'annual2024', 'pages': [9, 38], 'finding': '2022—2024三年无利润分配；2024实收基金表无拆分／折算调整。未取得2023年度拆分表。'},
        {'id': 'annual2025', 'pages': [9, 41], 'finding': '复用107：2023—2025三年无利润分配；2025无拆分／折算调整。'},
        {'id': 'index2022', 'pages': [1, 3], 'finding': '2022年4月V1.3方法附表将中证能源指数、800能源、000928及399928列于同一行；仅确认身份。'},
        {'id': 'interim2026', 'pages': [1, 2, 29, 33, 37], 'finding': '报告截至20260630，H1未分配及未拆分；8月27日为托管人复核、8月31日为送出日期。期后事项截至未注明的财报批准日，不能替代批准日。'}]
    rights = {**checked, 'claims': claims, 'original_pages_visually_reviewed': visual,
        'cash_distribution_2019_through2025_covered': True, 'h1_2026_no_distribution_supported': True,
        'direct_2023_share_action_statement_available': False, 'issuer_approval_date_certified': False,
        'issuer_rights_20260701_through20260716_covered': False,
        'retained_window_rights_and_index_identity_ready': False,
        'historical_index_constituents_or_weights_certified': False,
        'all_vendor_rows_consistent_with_zero_actions': True,
        'judgment': 'Vendor1222日数值自洽，但预注册要求发行人证据覆盖原缺失期间。中报的批准日没有实际日期；不能以托管复核日、送出日或目录日期补造该边界。',
        'incidental_issuer_performance_seen_not_used': True, 'first_vintage_certified': False}
    write_json(OUT/'rights-review.json', rights)
    for path in CODE:
        assert file_hash(path) == read_json(OUT/'plan.json')['source_contract']['code_refs'][path.name]['sha256']
    assert not any((OUT/name).exists() for name in ['market', 'snapshot44', 'run', 'accounts.json', 'market-validation.json'])
    result = {'status': 'inconclusive', 'execution_status': 'source_review_complete_issuer_window_gate_not_met',
        'source_ready_for_development': False, 'candidate_designed': False, 'candidate_returns': None,
        'new_requests': 6, 'new_provider_calls': 0, 'new_pdf_count': 5, 'reused_pdf_count': 1,
        'pdf_pages': 348, 'visual_original_pages': 13, 'raw_daily_rows': 1222, 'previous_close_seams_checked': 1221,
        'historical_index_code_alias_certified': True, 'complete_issuer_action_history_certified': False,
        'native_Base_accounts': 0, 'native_tables_equal': 0, 'carriers': 43, 'deployment_qualified': False,
        'observed': '六次请求取得五份新PDF和一份目录页；复用2025年报，共六PDF／348页、13原页目视核对。000928／399928身份及2019—2025无分配已核实；2026上半年无分配。1,222日行情／因子及1,221前收衔接无冲突。',
        'explanation': '中期报告期后事项限定到未注明的财报批准日，8月27日托管复核和8月31日送出不等于批准日；尚不能独立覆盖20260701—20260716。2023年度拆分表亦未直接取得。按108冻结前置门停止，不把数值一致或空分红回执单独当完整权益证明。',
        'failure_boundary': '这是来源资格未完成，不是策略负收益。原44载体Base对账未运行，当前43载体保持。指数别名不证明全期成份权重；保留版本、历史首发、能源股票映射、功效、未来确认及部署分别记录，均未自动认证。',
        'next_action': '复用107／108原件和全部已通过核对；只寻找能明确覆盖20260701—20260716及2023拆分的已发布发行人证据或可靠完整事件记录。先核对具体新路线与历史，另行同账本有界登记；补齐原权益门后才执行已冻结的44载体Base对账，不设计A209。',
        'reopen_condition': '具有实际日期的发行人批准／权益事件证据，或可验证的完整发行人行动记录，覆盖原窗口；不得复取相同文件、缩短窗口或将送出日期充作批准日。',
        'memory_application': read_json(DISCOVERY/'discovery.json')['memory_application'],
        'all_old_trials_and_failures_preserved': True, 'encoding_failure_and_original_bytes_preserved': True,
        'incidental_issuer_performance_seen_not_used': True, 'new_unseen_sample_claimed': False}
    shutil.copyfile(__file__, OUT/Path(__file__).name)
    result['review_code_ref'] = ref(__file__)
    write_json(OUT/'review.json', result)
    print(json.dumps(result, ensure_ascii=False), flush=True)


def audit():
    assert not AUDIT.exists(); AUDIT.mkdir()
    store = CentralStore(); ledger = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT)
    before = ledger.status(); state = before['state']; handoff = ledger.handoff(compact=True)
    report = read_json(ROOT/'reports/aer-energy-input.json')
    assert before['sha256'] == report['handoff']['ledger_sha256'] and state['lease'] is None
    assert not handoff['pending_trials'] and handoff['new_trials'] == 108 and handoff['next_round'] == 209
    assert handoff['plan_allocation'] == {'engineering': 90, 'research': 18} and not handoff['deployment_allowed']
    original = read_json(PREP/'lane-before.json')['state']; old = ledger.mandate(original)
    assert {k:v for k,v in state['trials'].items() if k != TRIAL} == original['trials']
    assert {k:v for k,v in state['directions'].items() if k != DIRECTION} == original['directions']
    for key in ['rounds', 'confirmations']:
        assert state[key] == original[key]
    assert state['exposures'][:-1] == original['exposures'] and state['exposures'][-1]['trial_id'] == TRIAL
    assert state['versions'][:-1] == original['versions']
    mandate = deepcopy(ledger.mandate(state)); increment = read_json(PREP/'revision-preservation.json')['storage_increment']
    for key, delta in [('trials',1), ('attempts',1), ('data_calls',6), ('seconds',0), ('storage_bytes',increment)]:
        assert mandate['budget'][key]-old['budget'][key] == delta
    for key in ['budget', 'plan_allocation', 'requirements_ref']:
        mandate[key] = old[key]
    assert mandate == old and len(mandate['constraints']['assets']) == 43
    for key, delta in [('trials',1), ('attempts',1), ('data_calls',6)]:
        assert state['used'][key]-original['used'][key] == delta
    for key in ['seconds', 'storage_bytes']:
        assert abs(state['used'][key]-original['used'][key]-report['usage'][key]) < 1e-7
    trial = state['trials'][TRIAL]
    assert trial['status'] == 'completed' and len(trial['attempts']) == 1 and trial['outcome']['finding'] == report['result']
    create = ['powershell', '-NoProfile', '-File', str(ROOT/'tools/Manage-ResearchTemporary.ps1'),
        '-Action', 'Create', '-Workspace', str(ROOT), '-Owner', 'source108-nas-restore']
    created = json.loads(subprocess.check_output(create, cwd=ROOT, encoding='utf-8-sig')); temp = Path(created['root'])
    assert temp.resolve().is_relative_to(ROOT/'artifacts'); write_json(AUDIT/'temporary-created.json', created)
    bundles = []
    for directory in [DISCOVERY, PREP, OUT]:
        sha = file_hash(directory/'artifact_bundle.json'); manifest = read_json(store.resolve(sha))['files']; dest = temp/directory.name
        receipt = store.restore_tree(sha, dest)
        for name, obj in manifest.items():
            assert file_hash(dest/name) == obj['sha256'] == file_hash(directory/name)
        bundles.append({'directory':directory.name, 'sha256':sha, 'restored_members':receipt['files']})
    recovered = temp/OUT.name; independent = verify_sources(recovered)
    rights = read_json(recovered/'rights-review.json')
    assert not rights['retained_window_rights_and_index_identity_ready'] and not rights['issuer_approval_date_certified']
    assert len(rights['original_pages_visually_reviewed']) == 13
    for row in rights['original_pages_visually_reviewed']:
        assert file_hash(recovered/row['png']) == row['sha256']
    for path in CODE:
        assert file_hash(path) == trial['source_contract']['code_refs'][path.name]['sha256'] == file_hash(recovered/path.name)
    assert file_hash(__file__) == report['result']['review_code_ref']['sha256'] == file_hash(recovered/Path(__file__).name)
    assert not any((recovered/name).exists() for name in ['market', 'snapshot44', 'run', 'accounts.json'])
    write_json(AUDIT/'recovery-validation.json', {'bundles':bundles, 'independent_checks':independent,
        'restored_members':sum(r['restored_members'] for r in bundles), 'visual_hashes_verified':13,
        'old107plans106attempts_preserved':True, 'current43assets_and_science_preserved':True,
        'all_failures_preserved':True, 'central_sha256':before['sha256']})
    clean = create.copy(); clean[clean.index('Create')] = 'Clean'; clean.extend(['-Root', str(temp), '-Verified'])
    cleanup = json.loads(subprocess.check_output(clean, cwd=ROOT, encoding='utf-8-sig'))
    assert cleanup['status'] == 'cleaned' and not temp.exists(); write_json(AUDIT/'temporary-cleanup.json', cleanup)
    checks = project_check(AUDIT/'project', PROJECT)
    diff = subprocess.run(['git', 'diff', '--check'], cwd=ROOT, capture_output=True, text=True); assert diff.returncode == 0
    write_json(AUDIT/'project-validation.json', {'files':checks, 'git_diff_check':True, 'evaluator_changed':False, 'new_accounts':0})
    assert ledger.status() == before
    bundle = store.freeze_tree(AUDIT)
    result = {'source_ref':report['evidence_ref'], 'audit_ref':bundle,
        'verified_members':sum(r['restored_members'] for r in bundles), 'ledger_sha256':before['sha256'],
        'temporary_restore_cleaned':True, 'current43assets_and_science_preserved':True,
        'source_ready_for_development':False, 'candidate_designed':False, 'deployment_qualified':False}
    path = ROOT/'reports/aer-energy-input-review.json'; write_json(path, result)
    obj = store.stage_object(path); store.register_objects([obj]); assert read_json(store.resolve(obj['sha256'])) == result
    print(json.dumps(result, ensure_ascii=False), flush=True)


if __name__ == '__main__':
    ap = argparse.ArgumentParser(); ap.add_argument('action', choices=['finding', 'audit'])
    {'finding':finding, 'audit':audit}[ap.parse_args().action]()
