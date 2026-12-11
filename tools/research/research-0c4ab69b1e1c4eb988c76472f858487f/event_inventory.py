"""Separate actual campaign computation from representative/checkpoint events."""
from quant_research.adapters.storage import read_json,write_json
from quant_research.adapters.research_efficiency import summarize
from quant_research.continuity.session import load_session,task_logs
from study import ledger,REPORT
l=ledger();body,path,_=load_session(l);s=summarize(task_logs(body,path));p=REPORT/'receipts/account-inventory.json';d=read_json(p)
ids={r['account_id'] for r in d['roles']};events=[e for e in s['outcomes'] if e.get('event',e.get('phase'))=='account_result']
main=[e for e in events if e.get('account_id') in ids];other=[e for e in events if e.get('account_id') not in ids]
d['campaign_event_scope']={'actual_result_events':len(main),'actual_new_events':sum(e['new_accounts'] for e in main),'actual_reused_events':sum(e['reused_accounts'] for e in main),
 'non_campaign_result_events':len(other),'non_campaign_events':other,'observation':'Checkpoint verification events are not extra account computations; representative account outside five-candidate campaign is not a sixth candidate.'}
assert d['campaign_event_scope']['actual_new_events']==d['unique_account_identities']==105
write_json(p,d);print(d['campaign_event_scope'],flush=True)
