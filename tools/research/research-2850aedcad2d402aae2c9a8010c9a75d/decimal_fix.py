from common import *
import shutil,json
from datetime import datetime,timezone
q=REPORT/'receipts/qa-before-first-account.json';write_json(REPORT/'receipts/qa-before-first-account-v1.json',read_json(q));dest=ART/'qa-source-v1';dest.mkdir()
for p in CODE.glob('*.py'):shutil.copyfile(p,dest/p.name)
write_json(REPORT/'receipts/parent-direction-approval.json',{'recorded_at_utc':datetime.now(timezone.utc).isoformat(),'approved_draft_ref':ref(REPORT/'plan-draft-v2.md'),'approved_definitions_ref':ref(ART/'draft-definitions-v2.json'),'parent':'/root','decision':'five directions approved; fix Decimal binary classification, uniqueperiod/awareavailable initialization and both available/report ages before targets; first fullreview await actual parent read before02','candidate_targets_or_returns_before_approval':0,'rejected_fixed_clock_targets_or_accounts':0,'fine_grained_message_delivery_timestamp':'not independently recorded; this is actual preservation time'})
p=CODE/'provider.py';s=p.read_text(encoding='utf8').replace('import json\n','import json\nfrom decimal import Decimal\n');s=s.replace("  vals=[float(x['values'][f]) for x in (cur,prior) for f in ('china','worldwide')]", "  decimals=[Decimal(str(x['values'][f])) for x in (cur,prior) for f in ('china','worldwide')]\n  if not all(x.is_finite() for x in decimals):return False,{}, {'source_reason':'nonfinite_decimal'}\n  vals=[float(x) for x in decimals]")
s=s.replace("delta=vals[0]/vals[1]-vals[2]/vals[3];world=vals[1]-vals[3]", "delta=decimals[0]*decimals[3]-decimals[2]*decimals[1];world=decimals[1]-decimals[3]")
s=s.replace("'china_share_change_fraction':delta,'worldwide_change_billions':world", "'china_share_change_fraction':float(decimals[0]/decimals[1]-decimals[2]/decimals[3]),'worldwide_change_billions':float(world)")
s=s.replace("'prior_source_age_days':(cutoff-pd.Timestamp(prior['available_at'])).total_seconds()/86400}", "'prior_source_age_days':(cutoff-pd.Timestamp(prior['available_at'])).total_seconds()/86400,'source_report_month_age_days':(date-pd.Period(cur['period'],freq='M').end_time.normalize()).days,'prior_report_month_age_days':(date-pd.Period(prior['period'],freq='M').end_time.normalize()).days}")
s=s.replace("p['semiconductor']=read_json(verify_ref(config['semiconductor_ref'],workspace))['records']", "p['semiconductor']=read_json(verify_ref(config['semiconductor_ref'],workspace))['records']\n require(len({r['period'] for r in p['semiconductor']})==len(p['semiconductor']),'duplicate semiconductor reportperiod')\n require(all(pd.Timestamp(r['available_at']).tzinfo is not None for r in p['semiconductor']),'semiconductor publication must be aware')")
p.write_text(s,encoding='utf8',newline='\n')
p=CODE/'test_boundaries.py';s=p.read_text(encoding='utf-8-sig');s+='''

def test_decimal_equal_ratio_and_older_report_arrives_late():
 r=records();r[0]['values']={'china':'0.1','worldwide':'0.3'};r[1]['values']={'china':'0.2','worldwide':'0.6'};r.append({'period':'2021-11','available_at':'2022-02-16T00:00:00Z','source_sha256':'old','values':{'china':'1','worldwide':'2'}})
 ok,s,m=P.source_signal(P.KINDS[0],pd.Timestamp('2022-02-16'),{'semiconductor':r},None);assert ok and s['information'][P.SEMI]==0 and s['matched'][P.SEMI]==1 and m['source_period']=='2022-01' and m['source_age_days']>0 and m['source_report_month_age_days']==16
''';p.write_text(s,encoding='utf8',newline='\n')
s=(CODE/'qa.py').read_text(encoding='utf8').replace("qa-before-first-account'","qa-before-first-account-v2'").replace("qa-before-first-account.json","qa-before-first-account-v2.json");(CODE/'qa_v2.py').write_text(s,encoding='utf8',newline='\n')
print('parent approval saved; original7QA/code preserved; Decimal corrected')
