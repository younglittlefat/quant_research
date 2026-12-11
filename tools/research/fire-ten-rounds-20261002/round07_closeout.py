"""Preserve and seal the seventh accepted serial round without replaying accounts."""
import argparse
from pathlib import Path

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import file_hash, read_json, write_json
from quant_research.continuity.session import reference

ROOT = Path(__file__).resolve().parents[3]
BATCH = 'fire-ten-rounds-20261002'
RUN = 'research-4f336a16ee924bf885421c11ba8b3b7d'
REPORT = ROOT / 'reports' / BATCH
RECEIPTS = REPORT / 'receipts/round-07'
LOGS = ROOT / 'artifacts' / BATCH
README = REPORT / 'README.md'
BRIEF = ROOT / 'tools/research' / BATCH / 'agent-brief.md'


def preserve():
    target = RECEIPTS / 'prior-parent-docs.json'
    assert not target.exists()
    refs = [reference(README), reference(BRIEF)]
    store = CentralStore()
    archived = store.archive_evidence(refs, ROOT)
    store.resolve_many(ref['sha256'] for ref in refs)
    write_json(target, {'refs': refs, 'archive': archived, 'NAS_readback': True,
                       'scope': 'Preserve parent README and brief before adding the seventh completed round; this is not a completion claim.'})
    store.archive_evidence([reference(target)], ROOT)
    store.resolve(reference(target)['sha256'])
    print('Pre-FIRE75 parent documents preserved and read back.', flush=True)


def archive(child_commit, merge_commit):
    store = CentralStore()
    target = RECEIPTS / 'parent-final-archive.json'
    assert not target.exists()
    retirement = read_json(RECEIPTS / 'retirement.json')
    participation = read_json(RECEIPTS / 'control-participation-check.json')
    assert retirement['status'] == 'preserved_and_pruned'
    assert participation['non_base_roles_checked'] == 115 and participation['NAS_readback']
    for ref in read_json(RECEIPTS / 'prior-parent-docs.json')['refs']:
        assert file_hash(Path(ref['path'])) == ref['sha256']
        store.resolve(ref['sha256'])
    merge_path = RECEIPTS / 'merge.json'
    assert not merge_path.exists()
    write_json(merge_path, {'sequence': 7, 'run_id': RUN, 'agent_name': '/root/fire_c_round_07',
                            'model': 'gpt-6.1-sol', 'reasoning_effort': 'xhigh',
                            'child_commit': child_commit, 'parent_merge_commit': merge_commit,
                            'status': 'accepted_merged_preserved',
                            'retirement_ref': reference(RECEIPTS / 'retirement.json'),
                            'control_participation_ref': reference(RECEIPTS / 'control-participation-check.json'),
                            'human_interpretation_ref': reference(RECEIPTS / 'human-interpretation-check.json')})
    text = README.read_text(encoding='utf-8')
    old = '目前6/10轮已完成、父验收、合入本批汇总分支并保全工作区；其余4轮继续串行。FIRE69—FIRE74中央均completed，各N/M/R=5/5/5，累计30次完整比较及全部经济复盘通过；父重建800角色场景的1600份双期摘要，搬移后650非Base角色按收益前声明核实际参与，NAS回读通过。'
    new = '目前7/10轮已完成、父验收、合入本批汇总分支并保全工作区；其余3轮继续串行。FIRE69—FIRE75中央均completed，各N/M/R=5/5/5，累计35次完整比较及全部经济复盘通过；父重建940角色场景的1880份双期摘要，搬移后765非Base角色按收益前声明核实际参与，NAS回读通过。'
    assert text.count(old) == 1
    text = text.replace(old, new)
    old_row = '|6|[FIRE74](../research-7afc15b58d80462b8ad047f3257504db/README.md)|5/5/5|[经济解释](round-06-economic-interpretation.md)|`D:/quant-research-cleanup/20261002/fire-ten-rounds/quant-research-fire-ten-20261002-06`|\n'
    row = '|7|[FIRE75](../research-4f336a16ee924bf885421c11ba8b3b7d/README.md)|5/5/5|[经济解释](round-07-economic-interpretation.md)|`D:/quant-research-cleanup/20261002/fire-ten-rounds/quant-research-fire-ten-20261002-07`|\n'
    assert text.count(old_row) == 1
    text = text.replace(old_row, old_row + row)
    paragraph = 'FIRE75最高普通年化6.216%，五项均低于真实Base，本轮五条精确升级路径关闭。01条件熵对无条件熵/持续率、03部分行业载荷对单行业、04低零报价对高金额/价位及05指定调节差对间接CFO只有局部事实，必要强控制、风险、提款财富与实付不支持升级。02对CFO只有8/17次目标差，原12门失败；五项公共Holm均1，不恢复资格。140角色/280摘要、115非Base参与及54提款现金检查通过，全轮零估值正数量行0、最多13槽。候选储备不足均0，但05负NP双费对照原生22日/固定8万元23日、强卖4次，例外保留。收益前方向撤回、来源/历史措辞与compact键名澄清、静态检查顺序偏差和父NAS登记顺序失败都保留，不称零错误。120唯一campaign账户、140物理manifest、121新事件（含代表1）和20复用事件分列；时钟未知按本轮最终回执保留。\n\n'
    marker = '上一批结果见[FIRE59—FIRE68]'
    assert text.count(marker) == 1
    README.write_text(text.replace(marker, paragraph + marker), encoding='utf-8')
    brief = BRIEF.read_text(encoding='utf-8')
    brief += '\n\nFIRE75已中央结案：01二态条件符号熵、02CFO扣指定D&A、03行业部分载荷、04低恰零报价比例、05指定非现金调节后差额的本轮升级路径全部关闭。01/03/04有对弱局部控制的优势，但均值符号/原值低方差/全池beta或反向更强；05原现金利润gap五情景更强；02仅8/17目标差且CFO五情景更强。下一轮先读最新中央全部复盘及父round-07-economic-interpretation.md，重新从真实Base目标、可用来源与未决经济问题选题，不固定十股50%或复制控制数，不把旧控制、排序变换或微改阈值当新机制。\n\nFIRE75来源与主张：低条件熵全符号反转不变，插件MLE及有效pair数量混淆保持；零/缺值任端排除不能跨间隔拼pair。行业部分beta须核每形成实际标签、最终peer池、同行数量和二因子可逆性，不以variance>0替代条件数。恰零报价从原始分报价判断，不能把存储浮点近零另设阈值；大量同分须核代码/行业选择。四独立来源问题加一灵活项是收益前调整，01/02保留variant家族关系；未复原FIRE67最长负串、FIRE68两年FCF或FIRE51扣非归母父，不能宣称升级这些原实现。\n\nFIRE75财务/执行：三个列示D&A不等完整资本消耗或维持现金；间接CFO、同源NP和有符号资产减值调节的部分差额不等完整间接桥或营运资本。直接/间接CFO八个不等形成行不抹平，未捕获列不填零；财务comp_type与每形成非银行/非银金融筛选是本次适用范围，不新增全局合同。全部角色本轮无零估值正数量，但仍按position_after核13槽。05负NP双费7月1日现金77,762.26、应付3,468、阈76,532故不置flag；随后22日置flag，固定8万元共23日；不将候选0推广为全部控制0。NAS需先登记对象再resolve，首次顺序失败已保留，账户与判断没有重算。\n'
    BRIEF.write_text(brief, encoding='utf-8')
    files = list(RECEIPTS.glob('*.json')) + list(REPORT.glob('round-07-*.md'))
    files += [README, BRIEF]
    files += list((ROOT / 'tools/research' / BATCH).glob('round07_*.py'))
    files += [p for p in LOGS.iterdir() if p.is_file() and
              (p.name.startswith('round07-') or p.name.startswith('round-07-')) and
              p.name != 'round07-parent-final-archive.stdout.txt']
    child = ROOT / 'reports' / RUN
    files += [child / p for p in ('README.md', 'process-deviations.md', 'completion.json',
              'receipts/closeout.json', 'receipts/archive.json', 'receipts/final-timing.json',
              'receipts/stable-completion-archive.json', 'receipts/seal-stdout-archive.json')]
    refs = [reference(p) for p in sorted(set(files))]
    archived = store.archive_evidence(refs, ROOT)
    store.resolve_many(ref['sha256'] for ref in refs)
    ended = read_json(child / 'receipts/seal-stdout-archive.json')
    store.resolve(ended['ended_seal_stdout_ref']['sha256'])
    seal = read_json(child / 'receipts/stable-completion-archive.json')
    store.resolve_many(ref['sha256'] for ref in seal['bundles'].values())
    write_json(target, {'sequence': 7, 'run_id': RUN, 'refs': refs, 'archive': archived,
                       'NAS_readback': True,
                       'scope': 'Final FIRE75 parent evidence, child stable seals and ended logs; this invocation stdout is registered after its writer exits.'})
    store.archive_evidence([reference(target)], ROOT)
    store.resolve(reference(target)['sha256'])
    print('FIRE75 parent final evidence archived', len(refs), flush=True)


def stdout():
    store = CentralStore()
    target = RECEIPTS / 'final-ended-stdout.json'
    assert not target.exists() and read_json(RECEIPTS / 'parent-final-archive.json')['NAS_readback']
    refs = [reference(LOGS / 'round07-parent-final-archive.stdout.txt')]
    archived = store.archive_evidence(refs, ROOT)
    store.resolve_many(ref['sha256'] for ref in refs)
    write_json(target, {'sequence': 7, 'run_id': RUN, 'refs': refs, 'archive': archived,
                       'NAS_readback': True, 'scope': 'Archive the already ended parent final-archive stdout.'})
    store.archive_evidence([reference(target)], ROOT)
    store.resolve(reference(target)['sha256'])
    print('FIRE75 parent ended stdout archived.', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('mode', choices=['preserve', 'archive', 'stdout'])
    parser.add_argument('--child-commit')
    parser.add_argument('--merge-commit')
    args = parser.parse_args()
    if args.mode == 'preserve':
        preserve()
    elif args.mode == 'archive':
        assert args.child_commit and args.merge_commit
        archive(args.child_commit, args.merge_commit)
    else:
        stdout()
