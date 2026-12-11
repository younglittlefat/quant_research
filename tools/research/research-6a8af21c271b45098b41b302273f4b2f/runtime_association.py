"""Authorized FIRE-only same-mandate runtime continuation and native item association."""
from copy import deepcopy
from quant_research.adapters.storage import write_json
from quant_research.continuity.session import load_session,prepare_session,replace_campaign_items,reference
from study import ROOT,RUN,OUT,REPORT,ledger

l=ledger();before=l.status()['state'];body,_,_=load_session(l,state=before)
assert body['run_id']==RUN and body['round_number']==69 and body['status']=='active'
assert not before['lease'] and not any(t['status'] in ('planned','retryable','running') for t in before['trials'].values())
oldmandate=deepcopy(l.mandate(before));oldsha=before['versions'][before['active_version']]['sha256'];originalclock=body['started_at'];oldflow=deepcopy(body['flow_identity'])
auth=reference(ROOT/'reports/fire-ten-rounds-20261002/item-replacement-fix.md')
l.revise({'mandate':oldmandate,'reason':'用户本十轮授权的FIRE69交付关联最小修复；经济合同字节保持，仅FIRE runtime接续原生零账户条目关联，不重置统计预算/曝光/时钟。','authorization_ref':auth})
after=l.status()['state'];assert l.mandate(after)==oldmandate and after['versions'][after['active_version']]['sha256']==oldsha
continued=prepare_session(l,run_id=RUN,resume=True)
assert continued['run_id']==RUN and continued['round_number']==69 and continued['started_at']==originalclock and continued['flow_identity']==oldflow
body,_,_=load_session(l);old=next(r['plan_ref'] for r in body['campaigns'] if '/campaign/' in r['plan_ref']['path'].replace('\\','/'));new=next(r['plan_ref'] for r in body['campaigns'] if '/campaign-v2/' in r['plan_ref']['path'].replace('\\','/'))
link=replace_campaign_items(l,old_plan_ref=old,new_plan_ref=new,item_ids=[f'FIRE69-{i:02}' for i in range(2,6)],reason_ref=reference(REPORT/'plan-v3-slot-fix.md'),reason='02旧零账户20股双袖因原生14槽在其账户收益前收窄为各6名；旧01比较/复盘完整保留，03—05经济目标规则保持但新driver另立campaign。01已见收益和旧02—05目标曝光保留，关联不认证旧经济定义、不增加候选或重置中央统计预算；原局部Holm5和子集4声明原件保持。')
write_json(REPORT/'receipts/runtime-item-association.json',{'run_id':RUN,'round':69,'runtime_commit':'fe549882cabff8b0ca7b4b9130e4283b52735090','local_cherry_pick':'0cbe11f','old_active_version':before['active_version'],'new_active_version':after['active_version'],'old_mandate_sha256':oldsha,'new_mandate_sha256':after['versions'][after['active_version']]['sha256'],'same_economic_mandate':True,'original_started_at':originalclock,'continued_started_at':continued['started_at'],'original_flow_preserved':continued['flow_identity']==oldflow,'no_new_accounts_or_reference_replays':True,'other_lane_changes':0,'authorization_ref':auth,'native_item_replacement':link})
print('FIRE69 original clock/economic mandate preserved;native zero-account02-05 item association registered',flush=True)
