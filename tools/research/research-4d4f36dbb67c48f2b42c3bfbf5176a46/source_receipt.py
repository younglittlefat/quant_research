from common import *
from quant_research.adapters.storage import read_json,write_json
from quant_research.continuity.session import reference,stage_session
import numpy as np
import pandas as pd

a=read_json(OUT/'source-final-audit.json')
proof=pd.read_parquet(OUT/'financial-common-proof.parquet')
cols=['p_income_oper_cost','fin_c_paid_goods_s','fin_n_cashflow_act','supplier_payable','prior64_balance_total_assets']
assert np.isfinite(proof[cols].to_numpy(float)).all()
p=read_json(OUT/'withdrawn-payment-proof.json')
assert p['positive_stock_nonzero_lag_events']==52
write_json(OUT/'withdrawn-payment-scope-correction.json',{'original_ref':reference(OUT/'withdrawn-payment-proof.json'),'screened_formation_pools_zero_lag':True,'native_positive_stock_events':14286,'native_positive_stock_nonzero_lag_events':52,'snapshot_entry_null':'entry key was not located; null is not absence of upstream dividend data','scope':'only eligible historical-year completed-payment events in the 17 screened pools are all zero; native whole-stock events are not all zero','returns_observed':False,'targets_generated':False})
draft=(REPORT/'plan-draft-v4.md').read_text(encoding='utf-8').replace('草案 v4','草案 v5').replace('`artifacts/research-sessions/<run>/source-audit-v2.json`','`artifacts/research-sessions/<run>/source-final-audit.json`').replace('1076—1569','1076—1575')
draft=draft.replace('原稿04派息ex-to-pay全零已撤回；','原稿04筛后17形成源池历史年已完成派息ex-to-pay全零已撤回；native全体14286个正现金股票事件另有52个非零lag，不能扩大为全native全零。withdrawn-payment-proof的snapshot_entry:null只是未定位该键，保留原件并关联withdrawn-payment-scope-correction；')
draft += '\n最终05每形成日最长串原值15—22个级数，最大同分组占17.3%—23.6%；目标形成后记录选中边界的同分及代码排序可能驱动名单的限制，不改同分规则。03自身负/非负组至少36/35对，peer负/非负组各至少40对，最终参考池等于选股源池。04所有五个财务字段在完整共同池均有限，未留到排名再筛。\n\n来源阶段继续价值复核：已解决直接父还原、原值/残差区分、跨会话桥恒等式、CFO自有日期及共同peer条件；支付延迟无变异已撤回并保留零账户证据。来源约30分钟仍有明确新增证据，现共同可用性和公式完成，剩余价值是冻结目标干预、真实账户及经济试验；若预检失败按既有流程保全并修受影响路径，不再扩来源步骤。最终仍未见本轮候选收益、未生成目标；原代表Base是必要执行验证。\n'
(REPORT/'plan-draft-v5.md').write_text(draft,encoding='utf-8')
write_json(REPORT/'receipts/source-final.json',{'plan_ref':reference(REPORT/'plan-draft-v5.md'),'policy_ref':reference(Path(__file__).with_name('policy_v5.py')),'source_rules_ref':reference(Path(__file__).with_name('sources_v3.py')),'audit_ref':reference(OUT/'source-final-audit.json'),'raw_diagnostics_ref':reference(OUT/'source-signal-diagnostics.parquet'),'financial_proof_ref':reference(OUT/'financial-common-proof.json'),'financial_detail_ref':reference(OUT/'financial-common-proof.parquet'),'all_financial_control_fields_finite':True,'payment_scope_correction_ref':reference(OUT/'withdrawn-payment-scope-correction.json'),'returns_observed':False,'targets_generated':False,'ranking_generated':False,'continuation_value':'source proof has progressed and is complete; next economical evidence is targets and real-account comparisons after parent direction review'})
finished=stage_session(ledger(),span_id=read_json(OUT/'phase-history.json')['span_id'])
write_json(OUT/'phase-history-ended.json',finished)
write_json(OUT/'phase-direction-wait.json',stage_session(ledger(),phase='parent_direction_wait'))
print('final draft/source receipt complete, candidate targets and returns still unobserved',flush=True)
