"""Archive real trial products, read them back, then close the one research task."""
from pathlib import Path
import argparse
import json
from quant_research.adapters.storage import read_json, write_json, file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity.contracts import require
from quant_research.continuity.session import reference, session_scope, task_progress, close_session, load_session
from quant_research.core.experiment import canonical_hash
from review import NAMES, CAUSES

RUN = 'research-b76c3de5d36341a5af23b060435b9749'


def main(workspace, finish=False):
    root = Path(workspace).resolve()
    out = root / 'artifacts/research-sessions' / RUN
    report = root / 'reports' / RUN
    ledger = MySQLResearchLedger('trend_following', workspace=root)
    state = ledger.status()['state']
    receipts = []
    with session_scope(ledger) as timer, timer.stage('candidate_archive_readback'):
        for model in NAMES:
            trial_id = 'TREND-R8-' + model.upper().replace('_', '-')
            trial = state['trials'].get(trial_id)
            if not trial or trial['status'] != 'completed':
                continue
            bundle = trial['artifact_manifest_ref']
            target = out / 'readback' / model
            if not target.exists():
                ledger.store.restore_tree(bundle['sha256'], target)
            manifest = read_json(ledger.store.resolve(bundle['sha256']))
            require(all(file_hash(target / name) == row['sha256'] for name, row in manifest['files'].items()), 'candidate readback differs')
            receipt = {'trial_id': trial_id, 'bundle': bundle, 'restored': str(target),
                       'members': len(manifest['files']), 'all_hashes_passed': True,
                       'account_manifests': len(list(target.glob('accounts/*/manifest.json')))}
            path = report / 'receipts' / (model + '-readback.json')
            if path.exists():
                require(read_json(path) == receipt, 'preserve original readback receipt')
            else:
                write_json(path, receipt)
            receipts.append(reference(path))
    progress = task_progress(ledger)
    write_json(report / 'progress.json', progress)
    print(json.dumps({k: progress[k] for k in ('N', 'M', 'R', 'ready')}, ensure_ascii=False), flush=True)
    if not finish:
        return
    require(progress['ready'] and progress['N'] >= 5 and progress['R'] == progress['M'], 'round incomplete')
    require(len(receipts) == len(NAMES), 'not all trial archives restored')
    require(canonical_hash(ledger.mandate(state)) == canonical_hash(read_json(out / 'mandate-before.json')), 'economic mandate changed')
    notes = read_json(report / 'economic-conclusions.json')
    summaries = []
    for model, name in NAMES.items():
        r = read_json(out / 'candidates' / model / 'economic-analysis.json')
        c = next(row for row in r['metrics'] if row['role'] == 'candidate:normal')
        b = next(row for row in r['metrics'] if row['role'] == 'deployed:normal')
        p = next(row for row in r['metrics'] if row['role'] == 'control:parent7:normal')
        report_name = 'review-correction.md' if model == 'breadth_budget' else 'review.md'
        summaries.append({'model': model, 'trial_id': r['trial_id'], 'name': name, 'report_name': report_name,
                          'cohort': r['cohort'], 'mechanism': CAUSES[model], 'economic_conclusion': notes[model],
                          'candidate': c, 'base': b, 'parent': p, 'all_roles': r['metrics'],
                          'comparisons': r['comparisons'], 'qualification': r['qualification'],
                          'failed_checks': r['failed_checks'], 'mechanism_target_check': r['mechanism_target_check'],
                          'review_ref': reference(report / 'candidates' / model / report_name),
                          'analysis_ref': reference(out / 'candidates' / model / 'economic-analysis.json')})
    first = read_json(out / 'candidates/tail_budget/review-order.json')
    require(first['completed_candidate_trials_at_review'] == ['TREND-R8-TAIL-BUDGET'], 'first review followed other candidates')
    result = {'run_id': RUN, 'progress': {k: progress[k] for k in ('N', 'M', 'R', 'ready')},
              'role_path_count': sum(len(r['all_roles']) for r in summaries), 'candidates': summaries,
              'new_independent_signal_families': 0, 'substantive_strategy_variants': len(summaries),
              'formal_replacements': 0, 'first_candidate_review_before_others_ref': reference(out / 'candidates/tail_budget/review-order.json'),
              'implementation_commit': '34a6ac7525fcfe1c44c38042c5d44712dc083b2a'}
    write_json(report / 'results.json', result)
    pct = lambda x: f'{x * 100:.3f}'
    text = f'# 趋势 Round8：五个完整候选与经济复盘\n\n任务 `{RUN}`。N={progress["N"]}/5，M={progress["M"]}，R={progress["R"]}，经济复盘100%，正式替代0。\n\n'
    text += '[收益前固定方案](plan.md)保留公式、历史差异与原资格。每角色10万元、空仓，2020-08-13至2026-09-08共1473会话；普通T+1、双倍滑点、T+2。真实部署Base为trend_current_default_family_mix，七资产父策略是增量机制对照。全年和滚动切片只是描述，不是新cohort或样本外。\n\n'
    text += '| 候选 | 净年化% | 波动% | 最大回撤幅度% | 对Base年化差pp | 对父策略年化差pp | 佣金元 | 滑点元 |\n|---|---:|---:|---:|---:|---:|---:|---:|\n'
    for r in summaries:
        c = r['candidate']
        text += f'| [{r["name"]}](candidates/{r["model"]}/{r["report_name"]}) | {pct(c["annual_return"])} | {pct(c["annual_volatility"])} | {pct(abs(c["max_drawdown"]))} | {pct(c["base_annual_return_gap"])} | {pct(r["comparisons"]["control:parent7"]["normal"]["annual_return_gap"])} | {c["fees_cny"]:.2f} | {c["slippage_cny"]:.2f} |\n'
    b, p = summaries[0]['base'], summaries[0]['parent']
    text += f'\nBase净年化{pct(b["annual_return"])}%、波动{pct(b["annual_volatility"])}%、最大回撤幅度{pct(abs(b["max_drawdown"]))}%；父策略分别{pct(p["annual_return"])}%、{pct(p["annual_volatility"])}%、{pct(abs(p["max_drawdown"]))}%。完整75条角色/路径结果和实际成本见results.json及各候选表；控制与情景不凑候选数。\n\n'
    for r in summaries:
        text += f'## {r["name"]}\n\n{r["mechanism"]}\n\n{r["economic_conclusion"]}\n\n原固定资格失败：'+', '.join(r['failed_checks'])+'。\n\n'
    text += '## 流程验收与归档\n\n无额外参考矩阵的趋势lane正常从N=0开新任务，未继承旧候选。只调整中央运行位置到本worktree，经济mandate哈希保持；原部署Base七步代表账户验证通过。首个尾部风险候选的15条路径完成后，先读实际目标、订单、直接父策略和费用并完成六项经济复盘，才执行其余四候选；review-order.json和中心先后记录可核对。每个候选均独立复盘，不照抄首份经济结论。\n\n'
    text += '每个正式trial已归档NAS，另目录恢复并逐成员哈希回读通过，receipts保留证明；公共结案批量登记沿用真实校验。缺失历史原件和未观测阅读时间保持未知。没有修改生产、降低控制/功效门槛、消费未来确认名额，也没有宣称全lane最优。当前历史版本、开盘容量、正式切换及未来确认的限制继续有效。\n'
    text += '\n本轮人工复盘发现广度预算的旧稿将未持有资产的0元选为最大贡献变化；原数字无误但经济解释无效。前四项逐一检查只有此项受影响，已按实际参与资产补充[当前更正](candidates/breadth_budget/review-correction.md)及[更正关系](candidates/breadth_budget/explanation-correction.json)，明确七资产全为负差、香港ETF为负差最小；[原稿](candidates/breadth_budget/review.md)与旧review保留，新delivery关联原trial，账户零重跑、候选数不增加。后续报告生成同步限定实际持仓资产，没有新增公共自然语言评分架构。\n'
    (report / 'README.md').write_text(text, encoding='utf-8')
    ledger.decide({'mode': 'paused', 'reason': 'Round8 authorized trend round completed five fixed candidates and every economic review; no qualified replacement.',
                   'next_action': 'Read this round and central history for a newly authorized research round; retain deployed Base.',
                   'resume_condition': 'A new user research objective; old exact failures and future qualification conditions remain applicable.'})
    write_json(report / 'handoff.json', ledger.handoff(compact=True))
    refs = [reference(report / name) for name in ('plan.md', 'results.json', 'progress.json', 'handoff.json', 'economic-conclusions.json')]
    refs += receipts
    refs += [reference(p) for p in sorted((root / 'tools/research' / RUN).glob('*.py'))]
    refs += [reference(p) for p in sorted((out / 'history').glob('*')) if p.is_file()]
    refs += [reference(p) for p in sorted((out / 'driver-logs').glob('*.log'))]
    refs += [reference(out / 'driver-syntax-check.json'), reference(out / 'candidates/tail_budget/formula-crosscheck.json')]
    refs += [reference(out / name) for name in ('source-before-design.json', 'mandate-before.json', 'handoff-before.json', 'trial-index-before.json', 'representative-ref.json', 'runtime-binding.json')]
    for model in NAMES:
        refs += [reference(report / 'candidates' / model / 'evidence.json')]
        refs += [reference(out / 'candidates' / model / name) for name in ('plan.json', 'registered.json', 'execution-receipt.json', 'economic-review.json', 'review-order.json')]
    receipt = close_session(ledger, evidence_refs=refs,
                            conclusion='Five fixed structural trend variants completed all same-cohort roles/paths and100% economic reviews, with first review before later candidates. True deployed Base retained; zero formal replacements. No production changes.')
    write_json(report / 'receipts/closeout.json', receipt)
    body, _, _ = load_session(ledger)
    final = body['closeout_ref']
    restored = ledger.store.resolve(final['sha256'])
    require(file_hash(restored) == final['sha256'], 'final closeout receipt missing or corrupt')
    write_json(report / 'receipts/closeout-object-readback.json', {'run_id': RUN, 'closeout_ref': final,
               'resolved_path': str(restored), 'sha256_passed': True})
    print(json.dumps({'run_id': RUN, 'task_status': receipt.get('task_status'), 'report': str(report / 'README.md')}, ensure_ascii=False))


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--workspace', required=True)
    parser.add_argument('--finish', action='store_true')
    args = parser.parse_args()
    main(args.workspace, args.finish)
