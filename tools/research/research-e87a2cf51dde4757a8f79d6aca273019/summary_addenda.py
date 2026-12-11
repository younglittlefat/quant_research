from common import *
import json
parts=['\n\n追加审计与计数精度：02普通/成本/延迟无行业实仓41/52/50日，全部仍有正目标，对应82/104/100买单原生reason均为policy_adjacent_reversal_cooldown；它按最近3个实际执行日期检查低于2000元反向小单，并非3个连续会话。不是现金/整手猜测。03无行业实仓0/0/0日，不把空集检查的True称冷却发生。见02[原账补注](candidates/AER248-02/industry-implementation-addendum.md)、[汇总及逐单SHA](candidates/AER248-02/industry-implementation-summary.json)；03[实施原件](candidates/AER248-03/industry-implementation-summary.json)。']
for item in ('AER248-02','AER248-03'):
 p=REPORT/'candidates'/item;q=read_json(p/'selection-count-precision-v2.json');raw=q['unordered_equal_weight_top2_sets'];rank=q['ordered_ranking_lists'];a=read_json(p/'industry-implementation-summary.json');native=[]
 for s in ('normal','cost','delay'):
  z=a['scenarios'][s];native.append(f"{s}原生正持仓篮子{z['basket']['distinct_positive_baskets']}种/{z['basket']['switches_between_positive_dates']}变化、主导{z['dominant']['switches_between_positive_dates']}变化")
 parts.append(f"{item}有序排名{rank['distinct']}种/{rank['changes_between_ready_dates']}变化；各5%规范化无序top2集合{raw['distinct']}种/{raw['changes_between_ready_dates']}变化，仅顺序变化{q['order_only_changes']}次。"+'；'.join(native)+f"。见[精度补注](candidates/{item}/selection-count-addendum-v2.md)与[计数原件](candidates/{item}/selection-count-precision-v2.json)。这些均不是event_blocks_v2或有效成交事件。原行业补注中的“名单”计数是有序字符串，本段实际使用更正口径。")
p=REPORT/'README.md';text=p.read_text(encoding='utf8');assert '追加审计与计数精度' not in text;p.write_text(text+'\n\n'.join(parts)+'\n',encoding='utf8');print(json.dumps({'summary_precision_addenda_applied':True,'readme_ref':ref(p)}))
