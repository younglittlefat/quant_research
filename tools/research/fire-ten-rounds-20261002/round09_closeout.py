"""Seal the ninth accepted serial round after preserving its complete worktree."""
import argparse
from pathlib import Path

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import file_hash, read_json, write_json
from quant_research.continuity.session import reference

ROOT = Path(__file__).resolve().parents[3]
BATCH = 'fire-ten-rounds-20261002'
RUN = 'research-8f71cf0e948e4323b0b41952c98a1ba6'
REPORT = ROOT / 'reports' / BATCH
RECEIPTS = REPORT / 'receipts/round-09'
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
    assert participation['non_base_roles_checked'] == 110 and participation['NAS_readback']
    assert human['status'] == 'passed' and human['native_roles'] == 135 and human['NAS_readback']
    for ref in read_json(RECEIPTS / 'prior-parent-docs.json')['refs']:
        assert file_hash(Path(ref['path'])) == ref['sha256']
        store.resolve(ref['sha256'])
    merge_path = RECEIPTS / 'merge.json'
    assert not merge_path.exists()
    write_json(merge_path, {'sequence': 9, 'run_id': RUN, 'agent_name': '/root/fire_c_round_09',
                            'model': 'gpt-6.1-sol', 'reasoning_effort': 'xhigh',
                            'child_commit': child_commit, 'parent_merge_commit': merge_commit,
                            'status': 'accepted_merged_preserved',
                            'retirement_ref': reference(RECEIPTS / 'retirement.json'),
                            'control_participation_ref': reference(RECEIPTS / 'control-participation-check.json'),
                            'human_interpretation_ref': reference(RECEIPTS / 'human-interpretation-check.json')})
    text = README.read_text(encoding='utf-8')
    old = '目前8/10轮已完成、父验收、合入本批汇总分支并保全工作区；其余2轮继续串行。FIRE69—FIRE76中央均completed，各N/M/R=5/5/5，累计40次完整比较及全部经济复盘通过；父重建1065角色场景的2130份双期摘要，搬移后865非Base角色按收益前声明核实际参与，NAS回读通过。'
    new = '目前9/10轮已完成、父验收、合入本批汇总分支并保全工作区；其余1轮继续串行。FIRE69—FIRE77中央均completed，各N/M/R=5/5/5，累计45次完整比较及全部经济复盘通过；父重建1200角色场景的2400份双期摘要，搬移后975非Base角色按收益前声明核实际参与，NAS回读通过。'
    assert text.count(old) == 1
    text = text.replace(old, new)
    row8 = '|8|[FIRE76](../research-31231ff314a84afaa4bb40fb610b9a4b/README.md)|5/5/5|[经济解释](round-08-economic-interpretation.md)|`D:/quant-research-cleanup/20261002/fire-ten-rounds/quant-research-fire-ten-20261002-08`|\n'
    row9 = '|9|[FIRE77](../research-8f71cf0e948e4323b0b41952c98a1ba6/README.md)|5/5/5|[经济解释](round-09-economic-interpretation.md)|`D:/quant-research-cleanup/20261002/fire-ten-rounds/quant-research-fire-ten-20261002-09`|\n'
    assert text.count(row8) == 1
    text = text.replace(row8, row8 + row9)
    paragraph = 'FIRE77最高普通年化6.051%，五项均低于真实Base。03公允价值调节低变化、04列示税费现金低变化只保留局部控制优势，跨年表现、实付覆盖及Base财富均不支持替代；05组合年度现金贪心下限胜均值但输直接逐股最小值父策略及TTM。01联合尾频率、02投资现金账面净gap当前升级主张关闭；02所选167/170股票形成席位为非零项精确抵消，不是独立事件或连续转现质量。父135角色/270摘要、110参与和52提款现金检查通过；全轮零估值正数量0、最多13槽，52提款角色原生及固定8万元不足、强卖和未付均0。115唯一campaign账户、135物理manifest、111新算事件（含代表1）、25复用分列。来源读取/审计失败、租入初稿零账户撤回、01 peer解释关联更正及父只读路径错误均保留；时钟缺口保持未知，不称零错误。\n\n'
    marker = '上一批结果见[FIRE59—FIRE68]'
    assert text.count(marker) == 1
    README.write_text(text.replace(marker, paragraph + marker), encoding='utf-8')
    brief = BRIEF.read_text(encoding='utf-8')
    brief += '\n\nFIRE77已中央结案：01联合严格下尾频率、02投资现金/账面净gap、05组合年度现金贪心下限的当前升级主张关闭。03低公允价值调节变化与04低列示税费现金变化仅有局部控制优势，2024集中或2025转负、实付覆盖及Base风险财富仍限制判断；05虽提高已知历史年度向量下限，却输直接逐股最小值父和TTM五情景，不能以历史floor代替未来实付。下一轮读中央最新五项原文与父round-09-economic-interpretation.md，再从真实Base目标和实际来源选题，不固定十股40%或控制数，不把旧控制、换分母或阈值微调当新机制。\n\nFIRE77来源与排序：全共同池leave-one-out中位数peer没有行业中性化或残差化；严格线性25%分位、有效样本及自身/peer边际尾频率须明示，有限样本共同尾频率不等渐近尾依赖。C+S精确零平台与低毛规模不同；实际167/170非零项抵消，代码同分无经济含义，gross控制五场景更强。双年度FV至少一端非零仍可精确不变；税费含VAT，原tax源没有comp_type，不能借cash76元数据代替自己的时点和类型。组合min(sum annual vectors)不等sum(individual min)，逐股均值二级同分的实际影响须单查；本轮candidate/reverse各170步影响均0，不保证新公式也如此。\n\nFIRE77执行与归档：90%目标总仓位的10%现金是当时NAV比例，不是固定8万加2万保证；仍逐角色核原生max(0,80000-monthly_due)、固定8万元、实际强卖和应付。全部零估值正数量为0仍有最多13槽，不能从12正目标外推实际持仓。来源初稿、租入覆盖0—5后零账户撤回、语义substring误配、读路径失败及首项peer解释原件均保全；更正报告而未改账户。旧缓存成功页不等新API调用，当前投影也不证明缺失旧SHA恢复。\n'
    brief += '\nFIRE77交付布局偏差：子报告目录复制了父两份展开原账核验JSON，共8,502,950字节。旧路径和冻结字节保留，不为整理报告重跑或改写；后续只在reports保存摘要与NAS SHA引用，完整父核验矩阵复制到artifacts或直接引用，避免再次把展开账表提交进报告目录。临时目录清单沿本轮实际completion.local_delivery_roots及归档readbacks字段，不猜测必须存在housekeeping.json。\n'
    BRIEF.write_text(brief, encoding='utf-8')
    files = [p for p in RECEIPTS.glob('*') if p.is_file()] + list(REPORT.glob('round-09-*.md'))
    files += [README, BRIEF]
    files += list((ROOT / 'tools/research' / BATCH).glob('round09_*.py'))
    files += [p for p in LOGS.iterdir() if p.is_file() and
              (p.name.startswith('round09-') or p.name.startswith('round-09-')) and
              p.name != 'round09-parent-final-archive.stdout.txt']
    child = ROOT / 'reports' / RUN
    files += [child / p for p in ('README.md', 'process-deviations.md', 'process-deviations-addendum.json',
              'completion.json', 'receipts/closeout.json', 'receipts/archive.json',
              'receipts/final-timing.json', 'receipts/stable-completion-archive.json', 'receipts/seal-stdout-archive.json')]
    refs = [reference(p) for p in sorted(set(files))]
    archived = store.archive_evidence(refs, ROOT)
    store.resolve_many(ref['sha256'] for ref in refs)
    ended = read_json(child / 'receipts/seal-stdout-archive.json')
    store.resolve(ended['ended_seal_stdout_ref']['sha256'])
    seal = read_json(child / 'receipts/stable-completion-archive.json')
    store.resolve_many(ref['sha256'] for ref in seal['bundles'].values())
    write_json(target, {'sequence': 9, 'run_id': RUN, 'refs': refs, 'archive': archived,
                       'NAS_readback': True,
                       'scope': 'Final FIRE77 parent evidence, child stable seals and ended logs; this invocation stdout is registered after its writer exits.'})
    store.archive_evidence([reference(target)], ROOT)
    store.resolve(reference(target)['sha256'])
    print('FIRE77 parent final evidence archived', len(refs), flush=True)


def stdout():
    store = CentralStore()
    target = RECEIPTS / 'final-ended-stdout.json'
    assert not target.exists() and read_json(RECEIPTS / 'parent-final-archive.json')['NAS_readback']
    refs = [reference(LOGS / 'round09-parent-final-archive.stdout.txt')]
    archived = store.archive_evidence(refs, ROOT)
    store.resolve_many(ref['sha256'] for ref in refs)
    write_json(target, {'sequence': 9, 'run_id': RUN, 'refs': refs, 'archive': archived,
                       'NAS_readback': True, 'scope': 'Archive the already ended parent final-archive stdout.'})
    store.archive_evidence([reference(target)], ROOT)
    store.resolve(reference(target)['sha256'])
    print('FIRE77 parent ended stdout archived.', flush=True)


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
