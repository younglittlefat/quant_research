"""Seal the eighth accepted serial round after preservation; never replay accounts."""
import argparse
from pathlib import Path

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import file_hash, read_json, write_json
from quant_research.continuity.session import reference

ROOT = Path(__file__).resolve().parents[3]
BATCH = 'fire-ten-rounds-20261002'
RUN = 'research-31231ff314a84afaa4bb40fb610b9a4b'
REPORT = ROOT / 'reports' / BATCH
RECEIPTS = REPORT / 'receipts/round-08'
LOGS = ROOT / 'artifacts' / BATCH
README = REPORT / 'README.md'
BRIEF = ROOT / 'tools/research' / BATCH / 'agent-brief.md'


def archive(child_commit, merge_commit):
    store = CentralStore()
    target = RECEIPTS / 'parent-final-archive.json'
    assert not target.exists()
    retirement = read_json(RECEIPTS / 'retirement.json')
    participation = read_json(RECEIPTS / 'control-participation-check.json')
    human = read_json(RECEIPTS / 'human-interpretation-check.json')
    assert retirement['status'] == 'preserved_and_pruned'
    assert participation['non_base_roles_checked'] == 100 and participation['NAS_readback']
    assert human['status'] == 'passed' and human['native_roles'] == 125 and human['NAS_readback']
    for ref in read_json(RECEIPTS / 'prior-parent-docs.json')['refs']:
        assert file_hash(Path(ref['path'])) == ref['sha256']
        store.resolve(ref['sha256'])
    merge_path = RECEIPTS / 'merge.json'
    assert not merge_path.exists()
    write_json(merge_path, {'sequence': 8, 'run_id': RUN, 'agent_name': '/root/fire_c_round_08',
                            'model': 'gpt-6.1-sol', 'reasoning_effort': 'xhigh',
                            'child_commit': child_commit, 'parent_merge_commit': merge_commit,
                            'status': 'accepted_merged_preserved',
                            'retirement_ref': reference(RECEIPTS / 'retirement.json'),
                            'control_participation_ref': reference(RECEIPTS / 'control-participation-check.json'),
                            'human_interpretation_ref': reference(RECEIPTS / 'human-interpretation-check.json')})
    text = README.read_text(encoding='utf-8')
    old = '目前7/10轮已完成、父验收、合入本批汇总分支并保全工作区；其余3轮继续串行。FIRE69—FIRE75中央均completed，各N/M/R=5/5/5，累计35次完整比较及全部经济复盘通过；父重建940角色场景的1880份双期摘要，搬移后765非Base角色按收益前声明核实际参与，NAS回读通过。'
    new = '目前8/10轮已完成、父验收、合入本批汇总分支并保全工作区；其余2轮继续串行。FIRE69—FIRE76中央均completed，各N/M/R=5/5/5，累计40次完整比较及全部经济复盘通过；父重建1065角色场景的2130份双期摘要，搬移后865非Base角色按收益前声明核实际参与，NAS回读通过。'
    assert text.count(old) == 1
    text = text.replace(old, new)
    old_row = '|7|[FIRE75](../research-4f336a16ee924bf885421c11ba8b3b7d/README.md)|5/5/5|[经济解释](round-07-economic-interpretation.md)|`D:/quant-research-cleanup/20261002/fire-ten-rounds/quant-research-fire-ten-20261002-07`|\n'
    row = '|8|[FIRE76](../research-31231ff314a84afaa4bb40fb610b9a4b/README.md)|5/5/5|[经济解释](round-08-economic-interpretation.md)|`D:/quant-research-cleanup/20261002/fire-ten-rounds/quant-research-fire-ten-20261002-08`|\n'
    assert text.count(old_row) == 1
    text = text.replace(old_row, old_row + row)
    paragraph = 'FIRE76最高普通年化5.989%，五项均低于真实Base。04递延税净调节仅保留三必要控制五情景的局部收益与回撤优势；所选主要为异号抵消，2024/25控制差转负，净实付22.731%仍低于D分量/CFO/Base。01原共偏度、02扣少数股东混合支付、03剔列示营运现金、05扣净收购现金均不支持当前升级路径。父125角色/250摘要、100参与和48提款现金检查通过；05两控制十角色情景各679条002013正数量零估值记录，股份映射缺口按原件解释，未加回或重算。父首项把12槽误推全部角色的说法已撤回，子原13正确；来源SSL、历史投影覆盖及关联修复、旧草案撤回和时钟未知均保留，不称零错误。账户实际事件、归档和最终计时见本轮回执。\n\n'
    marker = '上一批结果见[FIRE59—FIRE68]'
    assert text.count(marker) == 1
    README.write_text(text.replace(marker, paragraph + marker), encoding='utf-8')
    brief = BRIEF.read_text(encoding='utf-8')
    brief += '\n\nFIRE76已中央结案：01原共偏度、02扣少数股东混合支付、03剔列示营运现金、05扣净收购现金的当前升级路径关闭；04净递延税调节只有对三个必要控制五情景的历史局部收益/回撤优势，仍不满足真实Base。04所选9—10股为D/L异号，2024/25年内对三控制均转负；净实付低于D分量/CFO/Base，不能称稳定税负或稳定分配。下一轮先读最新中央原文和父round-08-economic-interpretation.md，由真实Base目标、当前合同和实际来源重新选未决问题，不固定十股50%、控制数或强行复原未读旧父，也不把控制、反向、换分母或阈值微调当新机制。\n\nFIRE76来源/代数：原共偏度含线性beta乘peer三阶矩，不是beta中性或只针对下行；两会话mask须实际成对。P减少数股东分配仍含偿息，不等母公司普通股息；官方decr_oper_payable含义为经营性应收减少，不能按键名误解。列示营运现金与递延税调节是部分有符号现金流桥，不是完整自由现金或税务风险。n_disp_subs_oth_biz为取得子公司/营业单位支付净现金，负值须保留；不是处置收到现金。逐输入时点、上年资产、550日龄、每形成真实非金融行业与共同池已核，修订版仍非首发PIT。40页成功缓存不等已精确计数的API调用，第一次SSL失败及重试不可抹除。\n\nFIRE76执行/证据：正数量槽按逐角色原账核，首候选延迟账户确为13，不能从多数12外推或误责子报告。05 parent/extra各五场景002013零估值679行，需按本轮实际订单及官方权利条件解释，不把旧轮日期/持仓套来，不加回现金或改账。历史MySQL投影的不同logical_name曾共用同旧SHA目录而覆盖，当前投影需按身份与实际新SHA唯一命名；重建成功不代表缺失旧历史字节已恢复。旧索引、失败、现存被覆盖版本与关联更正均须保全。\n'
    BRIEF.write_text(brief, encoding='utf-8')
    files = [p for p in RECEIPTS.glob('*') if p.is_file()] + list(REPORT.glob('round-08-*.md'))
    files += [README, BRIEF]
    files += list((ROOT / 'tools/research' / BATCH).glob('round08_*.py'))
    files += [p for p in LOGS.iterdir() if p.is_file() and
              (p.name.startswith('round08-') or p.name.startswith('round-08-')) and
              p.name != 'round08-parent-final-archive.stdout.txt']
    child = ROOT / 'reports' / RUN
    files += [child / p for p in ('README.md', 'process-deviations.md', 'completion.json', 'housekeeping.json',
              'receipts/closeout.json', 'receipts/archive.json', 'receipts/final-timing.json',
              'receipts/stable-completion-archive.json', 'receipts/seal-stdout-archive.json')]
    refs = [reference(p) for p in sorted(set(files))]
    archived = store.archive_evidence(refs, ROOT)
    store.resolve_many(ref['sha256'] for ref in refs)
    ended = read_json(child / 'receipts/seal-stdout-archive.json')
    store.resolve(ended['ended_seal_stdout_ref']['sha256'])
    seal = read_json(child / 'receipts/stable-completion-archive.json')
    store.resolve_many(ref['sha256'] for ref in seal['bundles'].values())
    write_json(target, {'sequence': 8, 'run_id': RUN, 'refs': refs, 'archive': archived,
                       'NAS_readback': True,
                       'scope': 'Final FIRE76 parent evidence, child stable seals and ended logs; this invocation stdout is registered after its writer exits.'})
    store.archive_evidence([reference(target)], ROOT)
    store.resolve(reference(target)['sha256'])
    print('FIRE76 parent final evidence archived', len(refs), flush=True)


def stdout():
    store = CentralStore()
    target = RECEIPTS / 'final-ended-stdout.json'
    assert not target.exists() and read_json(RECEIPTS / 'parent-final-archive.json')['NAS_readback']
    refs = [reference(LOGS / 'round08-parent-final-archive.stdout.txt')]
    archived = store.archive_evidence(refs, ROOT)
    store.resolve_many(ref['sha256'] for ref in refs)
    write_json(target, {'sequence': 8, 'run_id': RUN, 'refs': refs, 'archive': archived,
                       'NAS_readback': True, 'scope': 'Archive the already ended parent final-archive stdout.'})
    store.archive_evidence([reference(target)], ROOT)
    store.resolve(reference(target)['sha256'])
    print('FIRE76 parent ended stdout archived.', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('mode', choices=['archive', 'stdout'])
    parser.add_argument('--child-commit')
    parser.add_argument('--merge-commit')
    args = parser.parse_args()
    if args.mode == 'archive':
        assert args.child_commit and args.merge_commit
        archive(args.child_commit, args.merge_commit)
    else:
        stdout()
