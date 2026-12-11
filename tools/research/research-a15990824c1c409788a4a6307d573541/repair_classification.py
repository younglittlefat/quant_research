from common import *
import shutil
old=Path(__file__).with_name('study.py');new=old.with_name('study_v2.py');assert not new.exists()
s=old.read_text(encoding='utf-8-sig');s=s.replace("'slot':'independent_exploration','classification':'unknown'","'slot':'independent_exploration','classification':'variant'")
s=s.replace("read_json(OUT/'feasibility.json')","read_json(OUT/'feasibility_v2.json')")
# Economic formulas/targets unchanged; no old campaign was ever registered.
new.write_text(s,encoding='utf8')
card=read_json(OUT/'feasibility.json');card['EMN56-04']['classification']='variant'
card['EMN56-04']['reason']+=' Historical classification resolved as a conditional price-reversal family variant, not a claim of a new mother mechanism. Exact novelty remains unproved and is not required or claimed.'
freeze(OUT/'feasibility_v2.json',card)
assert not (OUT/'campaign'/LANE/'plan.json').exists()
assert not (OUT/'campaign/_accounts').exists()
receipt={'reason':'guard_campaign forbids unknown classification; observed before campaign plan/workload/accounts','original_error':'continuity: unresolved novelty cannot enter a new campaign; {}','repair_scope':'classification only; formulas, universe, controls, cohort, fees, stops unchanged','old_provider_ref':session.reference(old),'new_provider_ref':session.reference(new),'old_feasibility_ref':session.reference(OUT/'feasibility.json'),'new_feasibility_ref':session.reference(OUT/'feasibility_v2.json'),'zero_accounts':True,'zero_plan':True,'economic_comparisons_replayed':0,'source_originals':[session.reference(OUT/'history/20260909_equity_market_neutral_emn52_broad_mainboard_formal.json'),session.reference(OUT/'history-selected-originals.json')]}
freeze(REPORT/'receipts/classification-repair.json',receipt)
p=REPORT/'candidates/EMN56-04/classification-correction.md';assert not p.exists();p.write_text('# EMN56-04 分类更正\n\n原 unknown 指检索覆盖不能证明新颖性；公共入口在 plan/workload/账户前拒绝。现据已读 EMN52D-09 和反转历史，将其明确登记为已知价格反转家族中的交易时段条件变体（variant）。独立探索指本轮选题来源，不宣称新母机制或首创。\n\n旧公式、日内符号条件、父/匹配/反向、cohort、费用和停止门全部保持；零账户，无收益曝光。原 study.py、feasibility.json 保留；实际版本 study_v2.py 与 feasibility_v2.json 引用见 receipts/classification-repair.json。\n',encoding='utf8')
p=Path(__file__).with_name('review.py');s=p.read_text(encoding='utf-8-sig').replace('from study import CANDIDATES','from study_v2 import CANDIDATES').replace("with_name('study.py')","with_name('study_v2.py')");p.write_text(s,encoding='utf8')
print(receipt)
