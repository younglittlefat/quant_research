"""Register exact historical bytes, verify old names, and archive bounded evidence."""
from datetime import datetime, timezone
from pathlib import Path
import json
import shutil
import time

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import file_hash, read_json, write_json
from quant_research.core.experiment import EvidenceError
from probe import ROOT, ART, REPORT, economic_snapshot


def main():
    started = time.perf_counter(); store = CentralStore(); REPORT.mkdir(parents=True, exist_ok=True)
    catalog = read_json(ART / 'exact-catalog.json')['items']
    recoveries = {r['original']['run_id']: r for r in read_json(ART / 'recovery-probe.json')}
    serializations = {r['original']['run_id']: r for r in read_json(ART / 'serialization-probe.json')}
    supplements = {r['original']['run_id']: r for r in read_json(ART / 'supplement-probe.json')}
    results = []
    for entry in catalog:
        original = entry['original']; run = original['run_id']; sha = original.get('sha256')
        result = {'original': original}
        files = list((ART / 'recovered' / run).glob('*')) if sha else []
        if files:
            assert len(files) == 1 and file_hash(files[0]) == sha
            doc = next(d for d in entry['documents'] if d['logical_name'] == original['logical_name'])
            assert files[0].stat().st_size == doc['byte_size']
            if run in serializations:
                details = serializations[run]; method = details['conversion']
            elif supplements.get(run, {}).get('matches'):
                details = supplements[run]['matches'][0]; method = details['operation'] + ' from same-iteration archived formal-run file; full original SHA matched'
                source = Path(details['source_path']); dest = ART / 'proven-source-bytes' / run / source.name
                dest.parent.mkdir(parents=True, exist_ok=True); shutil.copyfile(source, dest)
                assert file_hash(dest) == details['source_sha256']
            else:
                details = recoveries[run]['route']; method = details['kind'] + ': ' + details['operation']
            obj = store.stage_object(files[0], sha); obj['sources'] = [doc['object_uri'], str(files[0])]
            store.register_objects([obj])
            readback = store.legacy_document(run, original['logical_name'])
            assert readback['sha256'] == file_hash(Path(readback['path'])) == sha
            result.update(status='restored_exact_old_sha', original_bytes=doc['byte_size'], recovered_sha256=sha,
                          recovered_path=str(files[0]), method=method, method_evidence=details, readback=readback)
        elif sha:
            try:
                store.legacy_document(run, original['logical_name'])
            except EvidenceError as exc:
                result.update(status='unresolved_original_bytes', recovered_sha256=None, reason=exc.reason,
                              method='Original file and exact old outcome inputs unavailable; no recomputation or substitute card accepted.',
                              evidence='remaining-source-probe.json')
            else:
                raise AssertionError('A previously unresolved file became readable; inspect before publishing')
        else:
            detail = supplements[run]
            assert original['logical_name'] not in detail['registered_names']
            assert all(not any(p.endswith('/' + original['logical_name']) for p in h['files']) for h in detail['git_history'])
            try:
                store.legacy_document(run, original['logical_name'])
            except EvidenceError as exc:
                assert exc.reason == 'legacy document missing'
            else:
                raise AssertionError('Unexpected registered trend name')
            actual = store.legacy_document(run, 'summary.json')
            assert actual['sha256'] == detail['actual_summary']['source']['sha256']
            result.update(status='unregistered_request_name', recovered_sha256=None,
                          reason='Requested name appears in neither the exact MySQL run inventory nor any retained Git version of that run directory; no original SHA exists.',
                          method='Read the actual registered summary.json and its contract/hypotheses; do not invent a file or alias.',
                          registered_names=detail['registered_names'], actual_document={'run_id': run, 'logical_name': 'summary.json', 'sha256': actual['sha256']},
                          actual_summary=detail['actual_summary'], git_history=detail['git_history'])
        results.append(result)
    assert len(results) == 13
    counts = {s: sum(r['status'] == s for r in results) for s in ['restored_exact_old_sha', 'unregistered_request_name', 'unresolved_original_bytes']}
    assert counts == {'restored_exact_old_sha': 8, 'unregistered_request_name': 3, 'unresolved_original_bytes': 2}
    after = economic_snapshot(store); write_json(ART / 'economic-after.json', after)
    assert after == read_json(ART / 'economic-before.json'), 'Non-FIRE lane heads/events changed; investigate'
    body = {'observed_at_utc': datetime.now(timezone.utc).isoformat(), 'counts': counts, 'results': results,
            'scope': 'Only the 13 Round7 known historical lookup gaps. Ten registered SHA identities plus three unregistered trend names.',
            'backtests_run': 0, 'economic_reviews_recomputed': 0, 'new_strategy_candidates': 0,
            'legacy_document_rows_modified': 0, 'economic_lane_heads_and_events_unchanged': True,
            'qualification_changes': 0, 'all_registered_originals_recovered': False,
            'remaining_work': 'AER104/105 original mechanism_cards.csv require a retained original archive/snapshot. Reconstructed current research is not a replacement for those byte identities.'}
    write_json(ART / 'result.json', body)
    write_report(body)
    # Preserve scripts alongside all originals, source records, failed probes and the human report.
    archive = ART / 'delivery'; archive.mkdir(exist_ok=True)
    for source in (ROOT / 'tools/research/round7-history').glob('*.py'):
        target = archive / 'tools' / source.name; target.parent.mkdir(exist_ok=True); shutil.copyfile(source, target)
    shutil.copyfile(REPORT / 'README.md', archive / 'README.md')
    bundle = store.freeze_tree(ART)
    destination = Path('D:/bt_shared_data/quant_research/round7-history-readback') / bundle['sha256']
    restored = store.restore_tree(bundle['sha256'], destination)
    readback_result = read_json(destination / 'result.json')
    assert readback_result == body
    for result in results:
        if result['status'] == 'restored_exact_old_sha':
            p = destination / Path(result['recovered_path']).relative_to(ART)
            assert file_hash(p) == result['original']['sha256']
    receipt = {'observed_at_utc': datetime.now(timezone.utc).isoformat(), 'counts': counts,
               'artifact_bundle_ref': bundle, 'result_ref': {'path': str(ART / 'result.json'), 'sha256': file_hash(ART / 'result.json')},
               'report_ref': {'path': str(REPORT / 'README.md'), 'sha256': file_hash(REPORT / 'README.md')},
               'readback': restored, 'all_8_recovered_originals_read_back_from_new_directory': True,
               'economic_lane_heads_and_events_unchanged': True, 'verification_elapsed_seconds': time.perf_counter() - started}
    revision = store.put('operational_review', 'cross_lane/round7-history-20260920', receipt)
    receipt['operational_review'] = {'key': 'cross_lane/round7-history-20260920', 'revision': revision}
    write_json(REPORT / 'receipt.json', receipt)
    obj = store.stage_object(REPORT / 'receipt.json'); store.register_objects([obj])
    print(json.dumps({'counts': counts, 'bundle': bundle, 'receipt_sha256': obj['sha256'], 'revision': revision, 'readback': restored}, ensure_ascii=False), flush=True)


def write_report(body):
    lines = ['# Round7 历史缺口实机验收', '',
             '13 条已逐项核对：8 份文件恢复后与旧登记 SHA256、字节数完全一致，并恢复了旧逻辑名查询；3 条趋势记录是请求了未登记的文件名；2 份 AER 原件仍缺失。不能称为 13/13 原件恢复。', '',
             '本次没有运行策略回测、重新计算收益风险或重写经济复盘，因此新增候选/回测/复盘均为 0。这是历史原件恢复任务，不计入每轮 5 个候选配额，也不改变旧研究资格。', '',
             '| 原研究 / 文件 | 分类 | 具体恢复方法或原因 |', '| --- | --- | --- |']
    for r in body['results']:
        o = r['original']; label = {'restored_exact_old_sha': '精确恢复', 'unregistered_request_name': '原请求名称不成立', 'unresolved_original_bytes': '原字节仍缺失'}[r['status']]
        if r['status'] == 'restored_exact_old_sha':
            if 'JSON values to CSV' in r['method']:
                method = '使用已归档 JSON 原值、原 writer 字面列顺序与原换行格式恢复 CSV；整份旧 SHA 相同。'
            elif 'Iter104Spec' in r['method']:
                method = '使用已归档 JSON 原值及原 dataclass 键顺序恢复原缩进格式；整份旧 SHA 相同。'
            elif 'LF_to_CRLF' in r['method']:
                method = '已有原内容仅恢复 LF→CRLF 换行；整份旧 SHA 相同。'
            else:
                method = '从历史实际目录找到原文件，不改变任何字节。'
        elif r['status'] == 'unregistered_request_name':
            method = '精确 MySQL 目录和该 run 全部留存 Git 版本均无 research_item_contracts.json；改读实际 summary.json 的合同/假设，不制造同名文件。'
        else:
            method = '旧机制卡与其依赖的原 outcome CSV 都不可读；原路径、同 SHA 别名及精确 Git 路径无原件，保持缺证。'
        lines.append(f"| `{o['run_id']}` / `{o['logical_name']}` | {label} | {method} |")
    lines += ['', '逐份文件指纹如下；“相同”指原 SHA 与恢复后的实际字节 SHA 相同。无原 SHA 的 3 条请求不能用新文件补写成成功。', '',
              '| 原研究 | 原 SHA256 | 恢复 SHA256 | 字节数 |', '| --- | --- | --- | ---: |']
    for r in body['results']:
        o = r['original']; lines.append(f"| `{o['run_id']}` | `{o.get('sha256') or '未登记'}` | `{r.get('recovered_sha256') or '未恢复/不适用'}` | {r.get('original_bytes', '—')} |")
    lines += ['', '趋势的三个实际入口：', '']
    for r in body['results']:
        if r['status'] == 'unregistered_request_name':
            d = r['actual_document']; value = r['actual_summary']; kind = 'contract' if value.get('contract') else 'hypotheses'
            lines.append(f"- `{d['run_id']}`：`summary.json`，SHA `{d['sha256']}`，其 `{kind}` 包含该研究的实际定义；完整已登记文件列表和 Git 路径证据在归档 `result.json`。")
    lines += ['', '验收与限制：8 个原件均通过旧 `legacy_document(run, logical_name)` 实读；整个证据包从 NAS 恢复到另一目录，逐文件 SHA 复核。未修改旧 research_artifact 表、各 lane 正式头和事件、评价结果或生产配置；AER、趋势、股票的正式头/事件与调查前快照相同。完整回执及异目录路径见同目录 `receipt.json`。', '',
              'AER104/105 的整改边界：只有找到旧备份/存储快照中这两份卡片或其完整可验证原字节，才能关闭这两个缺口。现有代码重跑得到的新研究必须使用新身份，不能替代原文件。本轮保留错误路径、缺证原因和关联原 SHA，后续精确查找不会把它们当作“没研究过”。', '',
              '实现范围：仅增加一次性定点调查、原件登记和回读脚本，复用现有 NAS CAS 与 MySQL operational_review；没有新增公共存储层、自动全库下载器或数据库表。']
    (REPORT / 'README.md').write_text('\n'.join(lines) + '\n', encoding='utf-8')


if __name__ == '__main__':
    main()
