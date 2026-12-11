"""Preserve the independent QA evidence and verify a different-directory NAS restore."""
from datetime import datetime, timezone
from pathlib import Path
import inspect
import shutil
import subprocess
import sys

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import ResearchTiming, read_json, write_json, file_hash
from quant_research.markets import cash_account

from verify_accounts import ROOT, MAIN, ART, R6, OUT, SID


REPORT = ROOT/'reports/round7-treasury-qa'


def pct(value):
    return f'{value*100:.4f}%'


def main():
    receipt_path = REPORT/'receipt.json'
    assert not receipt_path.exists(), 'Do not overwrite a completed QA archive.'
    REPORT.mkdir(parents=True, exist_ok=True)
    accounts = read_json(OUT/'account-verification.json')
    reviews = read_json(OUT/'review-verification.json')
    cohorts = {c['cohort_id']: c for c in read_json(ART/'plan.json')['cohorts']}
    bases = {(r['cohort']['cohort_id'], r['scenario']): r['metrics'] for r in read_json(R6/'base-matrix/results.json')}
    code_files = [*('src/quant_research/'+name for name in accounts['actual_computation_files']),
                  'src/quant_research/continuity/reference_delivery.py',
                  'tests/test_treasury_theoretical.py']
    code_files += [p.relative_to(ROOT).as_posix() for p in (ROOT/'tools/research/round7-treasury-qa').glob('*.py')]
    snapshot = {}
    for relative in code_files:
        source = ROOT/relative
        target = OUT/'code'/relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, target)
        snapshot[relative] = file_hash(source)
    runtime = {'verified_at_utc': datetime.now(timezone.utc).isoformat(),
        'executable': sys.executable, 'python_version': sys.version,
        'workspace': str(ROOT), 'actual_cash_account_module': inspect.getfile(cash_account),
        'git_head': subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip(),
        'code_snapshot': snapshot, 'tests': {'final_distinct_tests': 13, 'passed': 13,
            'final_xml_sha256': file_hash(OUT/'final-fixture-results-v2.xml'),
            'earlier_xml': '11/12 test intermediate runs retained; do not sum counts.',
            'before_implementation': 'First fixture failed as expected because liquidity_mode did not exist; original XML retained.'},
        'state_authority': 'QA never wrote FIRE task, ledger, claims or production; root remains the sole lane writer.'}
    write_json(OUT/'runtime-context.json', runtime)
    lines = ['# Round7理论国债独立验收', '',
        '结论：用户选择的“理论期初全买”已满足本项账户、复盘与复用绑定验收。新增国债156/156个账户，逐账户经济复盘156/156；原每日Base和Top10的1716个账户保持原身份与结果，只追加新国债比较。整体1872项复盘齐全。原研究五候选数量不变，正式替代仍为0。整体任务结案由父任务在公共完成门和归档通过后执行，本验收不代写中心状态。', '',
        '普通情景为100万元在首个交易日扣费后买入可买的最大100股整手，分红只入现金；提款情景保留8万元准备金，首年每月支出4万元/12、每年增长2%，补储备时卖出ETF。理论国债所有成交不施加ADV容量；真实策略继续遵守原1%前序ADV20。保留真实价格、费用、整手、可售时点及分红现金账，不把理论结果说成可成交证明或保证无风险收益。', '',
        '## 验证与发现', '',
        '- 独立fixture最终13项通过：默认容量行为逐表不变、理论整手/现金/费用、现金分红不再投资、提款储备和强制卖出、其他执行阻断、其他证券/未知口径拒绝、静态T+2信息时点、缓存账户恢复审计、旧账户改名冒充理论身份被完成门拒绝。',
        '- 逐156账户核对全部账表、来源价和分红、现金/PNL、首日可买最大整手、只一次买入、提款只强制卖、全cohort日历、实际代码和身份。原60容量失败格确实新算，首单均超过旧容量；旧96格全部新身份，经济指标与原成功账户相同。',
        '- 原1716个计划cell及策略定义逐字段不变。追加复盘的原账户manifest SHA不变；指标、费用、年度风险及原分析保留，所有新差值均为同cohort同场景实际账户。',
        '- 本次验收没有重放任何真实历史账户。13项fixture是工程测试，不计研究候选。初始审查和fixture编写发生在子日志启动前，这段耗时保持未知。',
        '- 全156个国债账户未满足提款合计0元。26个窗口重叠，不能把窗口数量视为独立统计确认。', '',
        '## 26个cohort的国债普通情景', '',
        '| Cohort | 起止日期 | 交易日 | 年化收益 | 年化波动 | 最大回撤 | 相对每日Base年化收益差/百分点 |',
        '| --- | --- | ---: | ---: | ---: | ---: | ---: |']
    for row in accounts['rows']:
        if row['scenario'] != 'normal':
            continue
        c = cohorts[row['cohort_id']]; m = row['metrics']; base = bases[(row['cohort_id'], 'normal')]
        lines.append(f"| {row['cohort_id']} | {c['actual_start']}—{c['actual_end']} | {m['sessions']} | {pct(m['annual_return'])} | {pct(m['annual_volatility'])} | {pct(m['max_drawdown'])} | {(m['annual_return']-base['annual_return'])*100:+.4f} |")
    lines += ['', '完整六种场景及12个策略收益风险比较见[本轮对照报告](../round7-treasury/README.md)。该表来自独立读回的实际账表，不来自旧本金收益缩放。', '',
        '原96成功与60失败以及原SHA继续保留。源价/费用/分红/容量口径一致性、账户复用和经济复盘验收没有遗留失败。本轮不新增Round8。', '',
        '归档及另一目录逐SHA回读见[验收回执](receipt.json)。代码快照、原始失败与最终XML、逐账户核验JSON、复盘核验JSON和计时日志均随包保留。', '']
    (REPORT/'README.md').write_text('\n'.join(lines), encoding='utf-8')
    active = read_json(OUT/'active-timing.json')
    timer = ResearchTiming(active['clock'], run_id='round7-treasury-qa-20260920', lane='cross_lane',
                           root_run_id='research-45483c7bfbbf429a84db1d2fe63ee8b1')
    timer.finish_stage(active['span_id'])
    timer.finish_task()
    store = CentralStore()
    artifact_bundle = store.freeze_tree(OUT)
    report_bundle = store.freeze_tree(REPORT)
    readbacks = []
    for label, bundle in (('artifacts', artifact_bundle), ('reports', report_bundle)):
        target = Path('D:/bt_shared_data/quant_research/round7-treasury-qa-readback')/(label+'-'+bundle['sha256'][:16])
        assert not target.exists()
        readback = store.restore_tree(bundle['sha256'], target)
        manifest = read_json(store.resolve(bundle['sha256']))
        assert all(file_hash(target/name) == item['sha256'] for name, item in manifest['files'].items())
        readbacks.append({'label': label, **readback, 'all_file_sha256_verified': True})
    body = {'run_id': 'round7-treasury-qa', 'lane': 'cross_lane', 'status': 'passed',
        'original_task_id': 'research-45483c7bfbbf429a84db1d2fe63ee8b1',
        'new_accounts_verified': 156, 'reused_bindings_verified': 1716, 'economic_reviews_verified': 1872,
        'fixture_tests_passed': 13, 'formal_replacements': 0, 'real_replays_performed_by_qa': 0,
        'artifact_bundle': artifact_bundle, 'report_bundle': report_bundle, 'readbacks': readbacks,
        'account_verification_sha256': file_hash(OUT/'account-verification.json'),
        'review_verification_sha256': file_hash(OUT/'review-verification.json'),
        'result_sha256': reviews['source_result_sha256'], 'timing_sha256': file_hash(OUT/'timing.jsonl'),
        'documents': [{'path': 'reports/round7-treasury-qa/README.md', 'sha256': file_hash(REPORT/'README.md'),
                       'lane': 'cross_lane', 'run_id': 'round7-treasury-qa', 'purpose': '用户选择理论期初全买后的独立实机验收', 'status': 'passed'}]}
    revision = store.put('operational_review', 'cross_lane/round7-treasury-qa', body)
    assert store.get('operational_review', 'cross_lane/round7-treasury-qa', revision) == (body, revision)
    write_json(receipt_path, {**body, 'mysql_revision': revision, 'mysql_readback_passed': True})
    store.register_objects([store.stage_object(receipt_path)])
    print({'receipt': str(receipt_path), 'receipt_sha256': file_hash(receipt_path),
           'artifact_bundle': artifact_bundle['sha256'], 'report_bundle': report_bundle['sha256'],
           'mysql_revision': revision, 'readbacks': readbacks}, flush=True)


if __name__ == '__main__':
    main()
