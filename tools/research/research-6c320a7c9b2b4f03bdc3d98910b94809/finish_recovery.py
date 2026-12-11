"""Close existing reviewed accounts using only static evidence, without reruns."""
from pathlib import Path
import argparse
import json
import shutil

from quant_research.adapters.storage import read_json, write_json, file_hash
from quant_research.continuity.contracts import require
from quant_research.continuity.session import reference, load_session, task_progress, close_session
from workflow import context, RUN, MODELS, trial_name


def main(workspace):
    root, out, report, ledger = context(workspace)
    body, session_path, _ = load_session(ledger)
    require(body['status'] == 'active', 'inspect existing closeout instead of rewriting it')
    progress = task_progress(ledger)
    require(progress['ready'] and progress['N'] == 5 and progress['M'] == progress['R'] == 5,
            'existing delivery is incomplete')
    require(body['round_number'] == 56 and body['round_key'] == 'task:' + RUN,
            'research round identity changed')
    state = ledger.status()['state']
    require(state['lease'] is None, 'lane is executing')
    for model in MODELS:
        require(state['trials'][trial_name(model)]['status'] == 'completed', 'trial incomplete')
        require((out/'candidates'/model/'economic-review-final.json').is_file(), 'specific decision missing')
    snapshot = out/'session-before-closeout-recovery.json'
    if not snapshot.exists():
        shutil.copyfile(session_path, snapshot)
    original_script = root/'tools/research'/RUN/'close.py'
    old_log = out/'closeout-driver.log'
    note = report/'README-closeout-addendum.md'
    require(not note.exists(), 'preserve the prior correction note')
    note.write_text(
        '# 结案归档更正：已有回测重跑 0 次\n\n'
        '五个候选和全部经济复盘已完成，五个 trial 归档包均已异目录恢复并逐成员验证 SHA。'
        '首次结案脚本把正在重定向写入的 closeout-driver.log 纳入固定证据；'
        'close_session 随后向该日志写入进度，引用校验拒绝了变化的本地文件。'
        '脚本同时收集了可变的 session.json；本次恢复只纳入其静态副本，实时会话和当前日志均排除。'
        '这是一次性归档脚本错误，公共校验正常挡住了不一致，没有改变策略、账户或统计资格。\n\n'
        '原 close.py、已关闭的失败日志、五项即时复盘及最终复盘全部保留。'
        'README.md 已被中央经济复盘按 SHA 引用，因此不改旧字节，由本补充说明关联更正。'
        '恢复脚本 finish_recovery.py 只复核现有交付并完成 NAS 结案；新增回测、账户重跑均为 0。\n\n'
        f'- 原 README：`{report/"README.md"}`，SHA `{file_hash(report/"README.md")}`。\n'
        f'- 原脚本：`{original_script}`，SHA `{file_hash(original_script)}`。\n'
        f'- 原失败日志：`{old_log}`，SHA `{file_hash(old_log)}`。\n'
        f'- 静态会话快照：`{snapshot}`，SHA `{file_hash(snapshot)}`。\n', encoding='utf-8')
    paths = [p for p in report.rglob('*') if p.is_file()]
    paths += list((root/'tools/research'/RUN).glob('*.py'))
    paths += [p for p in (out/'history').glob('*') if p.is_file()]
    paths += [p for p in out.glob('*.json') if p.name != 'session.json']
    paths += list(out.glob('*.log'))  # Every .log is now closed; this run writes .txt.
    paths += list((out/'candidates').glob('*/*.json'))
    paths += list((out/'driver-logs').glob('*.log'))
    for directory in ('representative', 'representative-reference'):
        paths += [p for p in (out/directory).rglob('*') if p.is_file()]
    failed = root/'artifacts/continuous-research/trend_following/runs/TREND56-DOWNSIDE-OVERLAP'
    paths += [p for p in failed.rglob('*') if p.is_file()]
    refs = [reference(p) for p in sorted(set(paths))]
    receipt = close_session(ledger, evidence_refs=refs, conclusion=
        'Research56 completed five distinct fixed hypotheses and100% economic reviews, including two independent-from-Base explorations. All real-account control paths complete, no formal replacement, no production change.')
    write_json(report/'receipts/closeout.json', receipt)
    body, _, _ = load_session(ledger)
    close_ref = body['closeout_ref']
    resolved = ledger.store.resolve(close_ref['sha256'])
    require(file_hash(resolved) == close_ref['sha256'], 'closeout NAS hash mismatch')
    target = out/'final-readback'
    target.mkdir(exist_ok=True)
    shutil.copyfile(resolved, target/'closeout.json')
    require(file_hash(target/'closeout.json') == close_ref['sha256'], 'closeout copy hash mismatch')
    frozen = read_json(ledger.store.resolve(receipt['result_ref']['sha256']))
    selected = [ref for ref in frozen['evidence_refs'] if (
        '/tools/research/' in ref['path'].replace('\\', '/') or
        ref['path'] == str(old_log) or
        ref['path'].endswith('representative.json') or
        '/TREND56-DOWNSIDE-OVERLAP/' in ref['path'].replace('\\', '/'))]
    checks = []
    for index, ref in enumerate(selected):
        source = ledger.store.resolve(ref['sha256'])
        destination = target/(str(index)+'-'+Path(ref['path']).name)
        shutil.copyfile(source, destination)
        require(file_hash(destination) == ref['sha256'], 'static original readback mismatch')
        checks.append({'original_ref': ref, 'restored': str(destination), 'sha256_passed': True})
    state = ledger.status()['state']
    final = {'run_id': RUN, 'round_number': body['round_number'], 'round_key': body['round_key'],
             'task_status': body['status'], 'closeout_ref': close_ref, 'archive': receipt['archive'],
             'progress': {k:progress[k] for k in ('N', 'M', 'R', 'ready')},
             'closeout_restored': str(target/'closeout.json'), 'original_checks': checks,
             'lease': state['lease'],
             'pending_trials': [key for key, t in state['trials'].items() if t['status'] in ('planned','retryable','running')],
             'mode': state['mode'], 'new_backtests_during_recovery': 0}
    require(final['task_status'] == 'completed' and final['lease'] is None and not final['pending_trials'],
            'lane not fully closed')
    write_json(report/'receipts/final-verification.json', final)
    final_ref = reference(report/'receipts/final-verification.json')
    obj = ledger.store.stage_object(Path(final_ref['path']), final_ref['sha256'])
    ledger.store.register_objects([obj])
    require(file_hash(ledger.store.resolve(final_ref['sha256'])) == final_ref['sha256'], 'final verification missing on NAS')
    print(json.dumps({'task_status': body['status'], 'round_number': body['round_number'],
                      'closeout_ref': close_ref, 'final_verification_ref': final_ref, 'original_checks': len(checks)}), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--workspace', required=True)
    main(parser.parse_args().workspace)
