"""Update the batch entry points only after all ten accepted rounds are preserved."""
from pathlib import Path

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import file_hash, read_json, write_json
from quant_research.continuity.session import reference

ROOT = Path(__file__).resolve().parents[3]
REPORT = ROOT / 'reports/fire-ten-rounds-20261002'


def main():
    final = read_json(REPORT / 'receipts/aggregate-results.json')
    assert final['status'] == 'passed' and final['N'] == final['M'] == final['R'] == 50
    assert final['deployment_allowed_count'] == 0 and not any(final['return_above_base_by_scenario'].values())
    prior = read_json(REPORT / 'receipts/pre-final-documents.json')
    paths = [ROOT / 'AGENTS.md', ROOT / 'docs/README.md', REPORT / 'README.md']
    previous = {ref['path']: ref['sha256'] for ref in prior['refs']}
    assert all(file_hash(path) == previous[str(path)] for path in paths)
    best = final['metrics']['normal_return_pct']['max']
    coverage = final['metrics']['withdrawal_net_paid_coverage_pct']
    wealth = final['metrics']['withdrawal_total_wealth_cny']['max']
    base = final['base']
    cash = (f"普通净实付提款覆盖为{coverage['min']['value']:.3f}%—{coverage['max']['value']:.3f}%，"
            f"{len(final['net_paid_coverage_above_base'])}项高于Base的{base['withdrawal_net_paid_coverage_pct']:.3f}%；"
            f"最高提款含已付财富{wealth['value']/10000:.3f}万元（{wealth['candidate']}），"
            f"Base为{base['withdrawal_total_wealth_cny']/10000:.3f}万元。")
    ordinary_events = final['candidate_withdrawal_events']['withdrawal']
    cost_events = final['candidate_withdrawal_events']['withdrawal_cost']
    assert ordinary_events['unmet_withdrawal_cny'] == cost_events['unmet_withdrawal_cny'] == 0
    pressure = (f"50个候选各自普通提款路径累计有{ordinary_events['reserve_breach']:.0f}个储备不足账户日、"
                f"{ordinary_events['forced_sale_count']:.0f}次强卖；双费提款为{cost_events['reserve_breach']:.0f}个账户日、"
                f"{cost_events['forced_sale_count']:.0f}次强卖。两情景未付提款金额均为0。"
                '这是各候选账户的合计，不是一条合并投资路径；按时提款也不等于分配现金足额覆盖或本金不受侵蚀。')
    entry = REPORT / 'README.md'
    text = entry.read_text(encoding='utf-8')
    assert text.startswith('# FIRE再续十轮（进行中）') and '目前9/10轮' in text
    text = text.replace('# FIRE再续十轮（进行中）', '# FIRE69—FIRE78：十轮研究完成', 1)
    old = next(p for p in text.split('\n\n') if p.startswith('目前9/10轮'))
    new = ('十轮研究已完成并通过父验收，各子工作区均已归档回读和整体保全。FIRE69—FIRE78中央均completed，'
           '每轮N/M/R=5/5/5，共50个不同候选、50次完整比较、50个已回测候选全部经济复盘；'
           '父重建1335角色情景的2670份双期摘要，搬移后1085非Base角色按收益前声明核实际参与，NAS回读通过。'
           '每轮1872长期参考继承，旧参考重算0。正式替代0、新认证Base0，保持当前每日策略。'
           '百万本金、真实Base、原科学门和生产保持；无lease/pending，未来获授权新研究从中央领取task79。\n\n'
           f"最高普通净年化{best['value']:.3f}%（{best['candidate']}）仍低于真实Base的{base['normal_return_pct']:.3f}%；"
           '50项在普通、双费、T+2、提款和提款双费情景的年化收益均低于各自Base。'+cash+'\n\n'+pressure+'\n\n'
           '完整逐项数字见[五情景与提款总表](comparison-overview.md)和[CSV](comparison-overview.csv)；'
           '每行链接当前有效复盘、原复盘及关联说明。局部控制优势仍受跨年集中、必要强控制、来源修订、'
           '2019覆盖和独立未来确认限制；旧窗不能改称新样本外。'
           '合并退市后原账零估值不证明完整权利结算价值归零，相关角色的比较只按当前原账作描述。')
    text = text.replace(old, new, 1)
    row9 = next(line for line in text.splitlines() if line.startswith('|9|'))
    row10 = '|10|[FIRE78](../research-9e612f98ed274f5db0bd9bc6ecc9b501/README.md)|5/5/5|[经济解释](round-10-economic-interpretation.md)|`D:/quant-research-cleanup/20261002/fire-ten-rounds/quant-research-fire-ten-20261002-10`|'
    text = text.replace(row9, row9 + '\n' + row10, 1)
    last = next(p for p in text.split('\n\n') if p.startswith('上一批结果见'))
    ending = ('FIRE78最高普通年化9.263%，五项均低于真实Base。04正商誉低余额率只保留三必要控制五情景的历史局部收益优势；'
              '跨年差异、少数持仓贡献、实付覆盖和Base财富仍不支持替代。01联合组合风险、02涨停后开盘延续、'
              '03亏盈状态方差差、05低中心峰度有必要强控制否证。父核135角色/270摘要、110参与、52现金桥、'
              '26贡献及84年度切片；实际正数量最多11槽，零估值正数量行0。115唯一比较账户、135角色路径、'
              '116新算事件（含代表1）及20共享复用分列。五项公共Holm均1；来源和模板、首项现金基数、'
              '进度引用、更正前原件、首次closeout引用失败及私有修正均保留，计时未知不补填。\n\n'
              '提款储备原生门、固定8万元观察、强卖与未付分别解释，见[储备口径](reserve-metric-note.md)。'
              '目标权重作用于普通前一NAV或提款max(0,前一NAV−80000)，90%权重不等于提款账户只留10%NAV现金；'
              '[投资基数关联说明](allocation-semantics-note.md)更正旧文字，冻结原稿与账户不改写。'
              '正数量零估值仍占实际槽，见[持仓与估值](position-count-note.md)。\n\n'
              '十个研究worktree整体保全至`D:/quant-research-cleanup/20261002/fire-ten-rounds`。'
              '父汇总封存、主干状态和全部11个目录保全由[完成回执](completion.json)、[保全说明](cleanup.md)'
              '与[最终保全核验](housekeeping.json)记录。共享来源、Round3历史依赖和并行AER工作区保持。'
              '公共关联修复的74项不同定向测试最终通过，最终源文件SHA与测试回执一致；'
              '首次fixture失败、来源/辅助脚本错误、模型容量中断、收益后补证和未知计时均保留，不能称零错误或长期alpha改善。\n\n'
              '上一批结果见[FIRE59—FIRE68](../fire-ten-rounds-20261001-b/README.md)。本批授权已履行，'
              '不自动另开第11轮；后续新授权须新建中央task，不continue已结案研究。本批不是工程Round12。')
    text = text.replace(last, ending, 1)
    entry.write_text(text, encoding='utf-8')

    agents = ROOT / 'AGENTS.md'
    text = agents.read_text(encoding='utf-8')
    addition = (f"2026-10-03 FIRE再续十轮FIRE69—FIRE78已完成：十位全新gpt-6.1-sol / xhigh子代理各自新worktree严格串行，"
                '共50完整候选、50次完整比较、50已回测候选全部经济复盘；父核1335角色情景原账2670双期摘要及NAS，'
                '迁移后1085非Base角色情景参与核验通过。正式替代和新认证Base为0；'
                f"最高普通净年化{best['value']:.3f}%仍低于真实Base{base['normal_return_pct']:.3f}%。"+cash+
                '100万元、1872长期参考继承、旧参考重算0、生产和原科学门保持。收益前来源/直接控制/同分纠正、'
                '公司行动权利映射限制、储备与配置口径关联更正、首次结案引用失败及计时未知均保留，不称零错误。'
                '公共原生关联修复最终74项不同相关测试通过，未重跑旧账户。十task均completed，无lease/pending；'
                '下一获授权新研究从中央领取task79，不自动另开第11轮。十研究worktree已整体保全至'
                'D:/quant-research-cleanup/20261002/fire-ten-rounds；父汇总、主干和最终保全见'
                'reports/fire-ten-rounds-20261002/{README.md,comparison-overview.md,completion.json,housekeeping.json}。'
                '本任务保留并行AER工作区、共享来源与Round3依赖，不是工程Round12。')
    assert text.startswith('# Quant Research 工作契约\n\n')
    agents.write_text(text.replace('# Quant Research 工作契约\n\n', '# Quant Research 工作契约\n\n' + addition + '\n\n', 1), encoding='utf-8')

    docs = ROOT / 'docs/README.md'
    text = docs.read_text(encoding='utf-8')
    addition = ('[2026-10-03 FIRE再续十轮](../reports/fire-ten-rounds-20261002/README.md)：FIRE69—FIRE78由十位全新'
                'gpt-6.1-sol / xhigh子代理各自新worktree严格串行完成，50不同完整候选、50次完整比较及100%经济复盘；'
                '父核1335角色/2670双期摘要，迁移后1085非Base参与通过，正式替代及新认证Base0。'
                f"最高普通净年化{best['value']:.3f}%低于真实Base{base['normal_return_pct']:.3f}%；"+cash+
                '[逐项五情景总表](../reports/fire-ten-rounds-20261002/comparison-overview.md)链接有效复盘及旧件更正。'
                '百万本金、1872参考继承、旧参考重算0、生产和原科学门保持；来源/公司行动/配置口径限制、'
                '失败和未知计时不抹去。公共关联修复最终74项相关测试通过。十task completed，无lease/pending，'
                '下一获授权新task79；主干、归档回读及11个工作区保全见'
                '[完成回执](../reports/fire-ten-rounds-20261002/completion.json)和'
                '[保全说明](../reports/fire-ten-rounds-20261002/cleanup.md)。本批授权已履行，不是工程Round12。')
    assert '## 当前工程任务\n\n' in text
    docs.write_text(text.replace('## 当前工程任务\n\n', '## 当前工程任务\n\n' + addition + '\n\n', 1), encoding='utf-8')
    store = CentralStore()
    refs = [reference(p) for p in paths] + [reference(Path(__file__)), reference(REPORT / 'receipts/aggregate-results.json')]
    archive = store.archive_evidence(refs, ROOT)
    store.resolve_many(ref['sha256'] for ref in refs)
    receipt = REPORT / 'receipts/final-document-update.json'
    assert not receipt.exists()
    write_json(receipt, {'status': 'passed', 'previous_documents_ref': reference(REPORT / 'receipts/pre-final-documents.json'),
                         'refs': refs, 'archive': archive, 'NAS_readback': True})
    store.archive_evidence([reference(receipt)], ROOT)
    store.resolve(reference(receipt)['sha256'])
    print('Ten-round entry points updated from the accepted native aggregate; prior bytes preserved.', flush=True)


if __name__ == '__main__':
    main()
