"""Keep original FIRE54-04 review; register a source-score saturation caveat."""
from quant_research.adapters.storage import read_json, write_json
from quant_research.continuity.session import reference, economic_review, record_delivery
from study_v2 import OUT, REPORT, ledger

item='FIRE54-04'
old_path=OUT/'reviews'/item/'economic-review.json'
old=read_json(old_path)
analysis=dict(old['analysis'])
selected=read_json(OUT/'analysis'/item/'funding-clipping-diagnostic.json')
pool=read_json(OUT/'analysis'/item/'funding-clipping-pool.json')
assert selected['stock_target_rows']==170 and selected['clipped_plus_five']==166
analysis['hypothesis'] += ' 关联来源分布核验：170个候选入选股票目标中166个原覆盖比得分被预设上界截为+5；该算法在大多数入选者之间没有覆盖率幅度区分。'
analysis['controls_and_qualification'] += ' 联合来源分布显示截断后得分集中，原比较只能检验此截断规则/共同池组合的旧窗表现，不能证明连续覆盖率越高越好；原资格和账户不变。'
analysis['decision'] += ' 本补注将“覆盖率排名”解释收窄为主要是上界阈值筛选，不能声称实付分配的真实资金覆盖机制已按强弱排序受检。当前总股数估计、年度/滚动付款错配及+5饱和均未排除。重新检验须先在独立形成源预注册能保留分布分辨率且有付款日股数的比率，核实际选股得分差，再与现金率及FCF/资产双控制比较真实到账、财富与风险。'
correction=REPORT/'candidates'/item/'review-errata.md'
result=OUT/'campaign/bank_fire_cashflow/items'/item/'result.json'
l=ledger()
er=economic_review(l,comparison_id=old['comparison_id'],report_ref=reference(correction),analysis=analysis,
    evidence_refs=[reference(old_path),old['report_ref'],reference(result),
                   reference(OUT/'analysis'/item/'metrics.json'),
                   reference(OUT/'analysis'/item/'funding-clipping-diagnostic.json'),
                   reference(OUT/'analysis'/item/'funding-clipping-pool.json')],
    output=OUT/'reviews'/item/'economic-review-corrected.json')
record_delivery(l,item_id=old['comparison_id']+':economic-review-correction',
    comparison_id=old['comparison_id'],classification='new',status='completed',
    result_ref=reference(result),economic_review_ref=er)
write_json(REPORT/'receipts'/(item+'-review-correction.json'),
           {'item_id':item,'original_review_ref':reference(old_path),'correction_ref':er,
            'human_errata_ref':reference(correction),'accounts_recomputed':0})
print(item,'source-score caveat linked to original comparison',flush=True)
