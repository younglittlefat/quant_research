"""Latest linked economic reviews, v2 period coverage and literal account event counts."""
from common import ROOT,RUN,OUT,REPORT
from collections import Counter
from quant_research.adapters.storage import read_json,write_json
from quant_research.continuity.session import reference
rows=[];statuses=Counter()
revs={'FIRE71-02':'reserve-v2','FIRE71-04':'close-tolerance-v2'}
for i in range(1,6):
    item=f'FIRE71-{i:02}';rev=revs.get(item);suffix='-'+rev if rev else ''
    p=OUT/'reviews'/item/('economic-review'+suffix+'.json');e=read_json(p)
    assert e['complete'] and not e['errors'] and not e['missing_roles'] and e['summary_version']==2
    ss=e['account_summary'];assert ss['version']==2 and len(ss['roles'])==26
    for role,z in ss['roles'].items():
        assert z['version']==2 and z['account_identity_sha256']
        assert 'full_cohort' in z['periods'] and 'new_rule' in z['periods']
        for period,body in z['periods'].items():statuses[(period,body['status'])]+=1
        rows.append({'item':item,'role':role,'identity_sha256':z['account_identity_sha256'],'review_ref':reference(p),'periods':{k:{'sessions':v['sessions'],'status':v['status']} for k,v in z['periods'].items()}})
assert len(rows)==130
write_json(OUT/'final-v2-review-coverage.json',{'latest_review_role_paths':len(rows),'full_and_new_rule_periods':260,'summary_version':2,'status_counts':{str(k):v for k,v in statuses.items()},'scope':'Native summaries preserve unknown instrument classification and missing-field disclosures; latest linked report interpretations selected without overwriting originals. No additional accounts.','rows':rows})
inv=read_json(REPORT/'receipts/account-inventory.json')
old=read_json(ROOT/'reports/research-0c4ab69b1e1c4eb988c76472f858487f/receipts/account-inventory.json')
current_base={z['account_id'] for z in inv['roles'] if z['role'].startswith('base:')}
old_base={z['account_id'] for z in old['roles'] if z['role'].startswith('base:')}
assert current_base==old_base and len(current_base)==5
write_json(REPORT/'receipts/economic-summary-coverage.json',{'latest_review_role_paths':130,'full_and_new_rule_periods':260,'summary_version':2,'native_complete_reviews':5,'detail_ref':reference(OUT/'final-v2-review-coverage.json'),'same_five_base_identities_as_predecessor':True,'predecessor_inventory_ref':reference(ROOT/'reports/research-0c4ab69b1e1c4eb988c76472f858487f/receipts/account-inventory.json')})
text=f'''# FIRE71 实际账户与复用口径

本轮130角色路径，{inv['physical_manifests']}个campaign物理manifest与{inv['unique_account_identities']}个本campaign唯一identity。角色声明new/reused={inv['role_declared_new']}/{inv['role_declared_reused']}；105是五项非Base参与核验数，不能写成105个新算账户。

原时钟account_result实际new事件{inv['actual_new_events']}（110个campaign账户加1个代表验证），reused事件{inv['actual_reused_events']}（210个已完成条目checkpoint核验加20个本run复用）。checkpoint事件不能算节省计算或新增经济候选。首比较五Base标computed，此后四项各复用同五Base，identity集合与前驱FIRE70相同。本轮driver向OUT/campaign调用run_campaign，runner以该root/_accounts为RunStore；没有把前驱campaign目录作为本run cache导入。故报告为本run的五次Base新算事件，不是五个新认证Base，也不是1872参考重算。

最新解释关联选择02 reserve-v2与04 close-tolerance-v2，130角色原生v2全期/新规则共260摘要通过，unknown资产分类和缺字段仍按原摘要保留，额外暴露映射只作研究解释；原解释、全部更正及其stdout均保全。前驱五Baseidentity核对及本轮详细计数见receipts/economic-summary-coverage.json、account-inventory.json，原账与长事件表在artifacts/NAS。
'''
(REPORT/'execution-account-counts.md').write_text(text,encoding='utf-8')
print('Latest 130 role v2/260 period summaries and actual Base computation semantics checked',flush=True)
