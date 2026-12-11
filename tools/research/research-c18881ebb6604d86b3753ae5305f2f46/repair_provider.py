from pathlib import Path
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity.session import record_delivery, reference
from quant_research.adapters.storage import write_json
root=Path(__file__).resolve().parents[3];run='research-c18881ebb6604d86b3753ae5305f2f46';code=root/'tools/research'/run;out=root/'artifacts/research-sessions'/run;report=root/'reports'/run
old=code/'provider.py';new=code/'provider_v2.py';assert not new.exists()
s=old.read_text(encoding='utf-8-sig');s=s.replace("result['details']['receipt'].update({'model': model, 'arm': arm, 'signal_clock': 'T close to next raw open',\n        'optional_assets_reason': 'All seven carriers are conditional choices; no single asset or mandatory fixed leg is required by these hypotheses.'})","metadata = {'model': model, 'arm': arm, 'signal_clock': 'T close to next raw open',\n        'optional_assets_reason': 'All seven carriers are conditional choices; no single asset or mandatory fixed leg is required by these hypotheses.'}\n    for key, value in metadata.items():\n        result['details']['receipt'][key] = value")
assert '.update(' not in s;new.write_text(s,encoding='utf8')
s=(code/'workflow.py').read_text(encoding='utf8').replace("return 'TREND61-'+model.upper().replace('_','-')","return 'TREND61-'+model.upper().replace('_','-')+('-REPAIR1' if model=='coloss_budget' else '')").replace("RUN/'provider.py'","RUN/'provider_v2.py'")
s=s.replace("ledger.preflight()\n target=out/'candidates'/model/'plan.json';write_json(target,p);ledger.plan(p)","if model=='coloss_budget':p.update(repair_of='TREND61-COLOSS-BUDGET',repair_reason='Receipt DataFrame metadata scalar assignment only; no economic formula or previous accounts changed.',repair_refs=[reference(out/'provider-failure.json')])\n ledger.preflight()\n target=out/'candidates'/model/('plan-repair1.json' if model=='coloss_budget' else 'plan.json');require(not target.exists(),'preserve prior plan');write_json(target,p);ledger.plan(p)")
s=s.replace("out/'candidates'/model/'registered.json'","out/'candidates'/model/('registered-repair1.json' if model=='coloss_budget' else 'registered.json')")
assert 'repair_of=' in s;(code/'workflow_v2.py').write_text(s,encoding='utf8')
l=MySQLResearchLedger('trend_following',workspace=root);t=l.status()['state']['trials']['TREND61-COLOSS-BUDGET'];assert t['outcome']['status']=='infrastructure_failure'
write_json(out/'provider-repair-evidence.json',{'original_trial':t,'old_provider':reference(old),'corrected_provider':reference(new),'accounts_generated':0,'economic_formula_changed':False,'failure_ref':reference(out/'provider-failure.json')})
l.abandon({'trial_id':t['trial_id'],'reason':'Receipt DataFrame scalar dict assignment failed in prepare before account registration; original failure and provider bytes preserved.','next_action':'Same mechanism repair1 with per-column assignment; no candidate count increment.'})
record_delivery(l,item_id=t['trial_id'],classification='variant',status='blocked',trial_id=t['trial_id'],result_ref=reference(out/'provider-repair-evidence.json'))
(report/'implementation-error.md').write_text('# 收益前实现错误与修复\n\n首项目标预检中receipt为DataFrame，误用标量dict的update而失败。原trial正式记录infrastructure_failure，未生成比较账户/收益；原provider、plan、failure均保留。provider_v2只改逐列元数据赋值，TREND61-COLOSS-BUDGET-REPAIR1沿repair_of，同机制不增N。这个错误与58轮历史错误相同，说明执行者虽读历史仍未避免重复输出层错误，不能声称零错误或效率提升。\n\n收益前只读检索另有Windows通配路径报错和Python摘要一行式语法错误，改为限定目录与小脚本后完成。均未触及经济账户。父提醒simple分支可能退化；实际前两项没有注册simple，仅第三项以去金额的不同机制控制注册，无经济公式变化。\n',encoding='utf8')
# New helper revisions preserve originals and bind the corrected provider.
s=(code/'target_check.py').read_text(encoding='utf-8-sig').replace('from workflow import','from workflow_v2 import');(code/'target_check_v2.py').write_text(s,encoding='utf8')
s=(code/'test_provider.py').read_text(encoding='utf-8-sig').replace('from provider import','from provider_v2 import');(code/'test_provider_v2.py').write_text(s,encoding='utf8')
print('same mechanism repair preserved',reference(new))
