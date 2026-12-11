"""Seal the sixth accepted round's parent handoff, without replaying accounts."""
import argparse
from pathlib import Path

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import file_hash, read_json, write_json
from quant_research.continuity.session import reference

ROOT = Path(__file__).resolve().parents[3]
BATCH = "fire-ten-rounds-20261002"
RUN = "research-7afc15b58d80462b8ad047f3257504db"
REPORT = ROOT / "reports" / BATCH
RECEIPTS = REPORT / "receipts/round-06"
LOGS = ROOT / "artifacts" / BATCH
CHILD_COMMIT = "317763d1222d367bdb1641d7523ed06f83db729b"


def archive(merge_commit):
    store = CentralStore()
    target = RECEIPTS / "parent-final-archive.json"
    assert not target.exists()
    retirement = read_json(RECEIPTS / "retirement.json")
    participation = read_json(RECEIPTS / "control-participation-check.json")
    assert retirement["status"] == "preserved_and_pruned"
    assert participation["non_base_roles_checked"] == 100
    assert participation["NAS_readback"]
    prior = read_json(RECEIPTS / "prior-parent-docs.json")
    for ref in prior["refs"]:
        assert file_hash(Path(ref["path"])) == ref["sha256"]
        store.resolve(ref["sha256"])
    merge_path = RECEIPTS / "merge.json"
    assert not merge_path.exists()
    write_json(merge_path, {
        "sequence": 6, "run_id": RUN, "agent_name": "/root/fire_c_round_06",
        "model": "gpt-6.1-sol", "reasoning_effort": "xhigh",
        "child_commit": CHILD_COMMIT, "parent_merge_commit": merge_commit,
        "status": "accepted_merged_preserved",
        "retirement_ref": reference(RECEIPTS / "retirement.json"),
        "control_participation_ref": reference(RECEIPTS / "control-participation-check.json"),
        "human_interpretation_ref": reference(RECEIPTS / "human-interpretation-check.json"),
    })
    readme_path = REPORT / "README.md"
    text = readme_path.read_text(encoding="utf-8")
    old = "目前5/10轮已完成、父验收、合入本批汇总分支并保全工作区；其余5轮继续串行。FIRE69—FIRE73中央均completed，各N/M/R=5/5/5，累计25次完整比较及全部经济复盘通过；父重建675角色场景的1350份双期摘要，搬移后550非Base角色按收益前声明核实际参与，NAS回读通过。"
    new = "目前6/10轮已完成、父验收、合入本批汇总分支并保全工作区；其余4轮继续串行。FIRE69—FIRE74中央均completed，各N/M/R=5/5/5，累计30次完整比较及全部经济复盘通过；父重建800角色场景的1600份双期摘要，搬移后650非Base角色按收益前声明核实际参与，NAS回读通过。"
    assert text.count(old) == 1
    text = text.replace(old, new)
    row = "|6|[FIRE74](../research-7afc15b58d80462b8ad047f3257504db/README.md)|5/5/5|[经济解释](round-06-economic-interpretation.md)|`D:/quant-research-cleanup/20261002/fire-ten-rounds/quant-research-fire-ten-20261002-06`|\n"
    old_row = "|5|[FIRE73](../research-4d4f36dbb67c48f2b42c3bfbf5176a46/README.md)|5/5/5|[经济解释](round-05-economic-interpretation.md)|`D:/quant-research-cleanup/20261002/fire-ten-rounds/quant-research-fire-ten-20261002-05`|\n"
    assert text.count(old_row) == 1
    text = text.replace(old_row, old_row + row)
    paragraph = "FIRE74最高普通年化5.940%，全部低于真实Base；五项精确升级路径关闭。02税费剔除对CFO、03两表现金范围差对CE、05条件斜率差对正上行仅有局部优势，必要强控制、风险和提款财富不支持升级。02目标差仅5/17，原12次科学门失败；五项共同家族公共Holm均为1，不恢复资格。收益后发现非银金融分类及跨形成标签变化，原池和账户保留；04parent补入000935的代码贡献只是解释更正。01 parent五账户和04候选/parent十账户的公司行动映射缺口仍在，无现金加回或删股重算。私有预检断言、来源/PDF读取、汇总SyntaxError和人读数量更正均保留；不称零错误。105唯一campaign账户、125物理manifest、106新算事件（含代表1）和20复用事件分别报告。原时钟5955.170秒、未覆盖534.521秒未知；父125角色/250摘要、48提款现金及搬移后100参与检查通过。\n\n"
    marker = "上一批结果见[FIRE59—FIRE68]"
    assert text.count(marker) == 1
    readme_path.write_text(text.replace(marker, paragraph + marker), encoding="utf-8")
    brief_path = ROOT / "tools/research" / BATCH / "agent-brief.md"
    brief = brief_path.read_text(encoding="utf-8")
    brief += "\n\nFIRE74已中央结案：01负融资下降幅度HHI、02CFO减列示税费返还、03现金等价物减货币资金、04CFO与少吸收投资共同筛选、05上下行peer斜率差的本次精确升级路径关闭。02对CFO、03对CE及05对正上行仅保留局部历史差异，不满足必要强控、Base风险/财富/实付。下一轮先读中央最新completed全部复盘和父round-06-economic-interpretation.md，不机械固定50%股票或控制数，不把单边控制改名为新独立候选。\n\nFIRE74收益前代数检查：正下降量HHI=(1+条件CV²)/有效正下降数量，n并非下降频率，尺度不提供新机制。合并报表税费返还可能包括经常VAT；CE-M为两表范围差，不等已识别受限现金；吸收投资现金含合并范围，不等母公司股权稀释或股息融资。多singleton原生family=1与收益前声明的全五项共同家族分列；公共五项Holm全部1，仅描述，不复位中央累计曝光。\n\nFIRE74分类与执行学习：继承名为nonfinancial的字段和银行/证券/保险正则没有排除实际非银金融总类，且行业标签会随形成日变化。新财务假设先核真实共同池的实际代码、每形成标签和来源时点；不从helper名字推断语义。原合同没有全局非金融排除，不据此事后篡改旧池；全期代码贡献与逐时行业损益分开。必要来源共同mask、明确列示的零与缺值、前期资产和报告可用日都需核真实行。预检不能把科学12次目标差门误作合法描述性回测前置硬门；保留实际5次失败与全部比较。\n\nFIRE74公司行动/提款：01 parent的002013首次买晚于异议投票，而04候选及parent在投票日前持有；持有在册或后来增持仍不等有效反对票、连续持有及主动申报。每角色按本轮原账核权益条件与零估值会话，不能复用前轮数量。04普通提款一次强卖但收盘现金93681.02元、原生和固定8万元不足均0；双费路径变好不是成本因果改善。收益后分类、数量和覆盖率的关联更正保留旧原件，不重跑账户。\n"
    brief_path.write_text(brief, encoding="utf-8")
    files = list(RECEIPTS.glob("*.json")) + list(REPORT.glob("round-06-*.md"))
    files += [readme_path, brief_path]
    files += list((ROOT / "tools/research" / BATCH).glob("round06_*.py"))
    files += [p for p in LOGS.iterdir() if p.is_file() and
              (p.name.startswith("round06-") or p.name.startswith("round-06-")) and
              p.name != "round06-parent-final-archive.stdout.txt"]
    child = ROOT / "reports" / RUN
    files += [child / p for p in ("README.md", "process-deviations.md", "completion.json",
              "receipts/closeout.json", "receipts/archive.json", "receipts/final-timing.json",
              "receipts/stable-completion-archive.json", "receipts/ended-stdout.json",
              "receipts/summary-script-correction.json", "receipts/classification-gap-v2.json")]
    refs = [reference(p) for p in sorted(set(files))]
    archived = store.archive_evidence(refs, ROOT)
    store.resolve_many(ref["sha256"] for ref in refs)
    ended = read_json(child / "receipts/ended-stdout.json")
    store.resolve_many(item["ref"]["sha256"] for item in ended["completed_stdout"])
    seal = read_json(child / "receipts/stable-completion-archive.json")
    store.resolve_many(ref["sha256"] for ref in seal["bundles"].values())
    write_json(target, {"sequence": 6, "run_id": RUN, "refs": refs,
                       "archive": archived, "NAS_readback": True,
                       "scope": "Final FIRE74 parent proofs, human explanations, retained corrections, child stable seals and ended parent logs. This invocation's stdout is registered separately after its writer exits."})
    store.archive_evidence([reference(target)], ROOT)
    store.resolve(reference(target)["sha256"])
    print("FIRE74 parent final evidence archived", len(refs), flush=True)


def stdout():
    store = CentralStore()
    target = RECEIPTS / "final-ended-stdout.json"
    assert not target.exists()
    assert read_json(RECEIPTS / "parent-final-archive.json")["NAS_readback"]
    refs = [reference(LOGS / "round06-parent-final-archive.stdout.txt")]
    archived = store.archive_evidence(refs, ROOT)
    store.resolve_many(ref["sha256"] for ref in refs)
    write_json(target, {"sequence": 6, "run_id": RUN, "refs": refs,
                       "archive": archived, "NAS_readback": True,
                       "scope": "Only the already ended parent final-archive stdout, registered separately after its writer exited0."})
    store.archive_evidence([reference(target)], ROOT)
    store.resolve(reference(target)["sha256"])
    print("FIRE74 parent ended stdout archived", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=["archive", "stdout"])
    parser.add_argument("--merge-commit")
    args = parser.parse_args()
    if args.mode == "archive":
        assert args.merge_commit
        archive(args.merge_commit)
    else:
        stdout()
