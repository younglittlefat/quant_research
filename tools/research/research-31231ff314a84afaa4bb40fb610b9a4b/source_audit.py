from sources import *
from quant_research.adapters.storage import write_json,read_json
from quant_research.continuity.session import reference
from quant_research.lanes.adapters import Context
from quant_research.lanes.fire_complements import FIRERound6
from urllib.request import urlopen
import re,ast
a=FIRERound6(Context(SNAPSHOTS,initial_cash=1e6));f,ev,A,same,C=load(a);rows=[]
for key in KEYS:
 for day in a.evaluation_sessions[::60]:
  p,z,st=eligible(f,day,ev,a,A,same,C,key);assert len(p)>=40 and int(p.groupby('industry').size().clip(upper=2).sum())>=10,(key,day,len(p))
  fs=FIELD_SETS.get(key,[]);fieldstats={c:{'nonmissing':int(p['cash76_'+c].notna().sum()),'zero':int(p['cash76_'+c].eq(0).sum()),'negative':int(p['cash76_'+c].lt(0).sum()),'positive':int(p['cash76_'+c].gt(0).sum())} for c in fs}
  rows.append({'key':key,'formation':str(day.date()),'pool':len(p),'industry_capacity':int(p.groupby('industry').size().clip(upper=2).sum()),'financial_labels':p.industry_name.value_counts().to_dict() if key!=KEYS[0] else None,'field_stats':fieldstats,**st})
 p2=[r for r in rows if r['key']==key];print(key,'pool',min(r['pool']for r in p2),max(r['pool']for r in p2),'nonzero',[(r['formation'],{c: r['pool']-s['zero'] for c,s in r['field_stats'].items()})for r in p2],flush=True)
write_json(OUT/'source-audit-v2.json',{'run':RUN,'source_ref':reference(OUT/'source-frame-v3.parquet'),'rows':rows,'targets_generated':False,'rankings_generated':False,'returns_observed':False,'coverage':'sourcecompanyformation andpublication coverage notstatisticalpower orfills','zeroaccountwithdrawal':'initial acquisition lessdisposal jointsource min21 pool unsupported; revised sourcequestion acquisitionpayment alone poolmin65,notfillmissing orrelax min40'})
dest=OUT/'documentation/cashflow44.html';dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes(urlopen('https://tushare.pro/document/2?doc_id=44',timeout=60).read());body=re.sub('<[^>]+>',' ',dest.read_text(encoding='utf-8'))
fields=sorted(set(sum(FIELD_SETS.values(),[])));contexts={c:body[max(0,body.find(c)-25):body.find(c)+200] for c in fields};assert all(body.find(c)>=0 for c in fields)
for p in Path(__file__).parent.glob('*.py'):
 if 'draft' not in p.name:ast.parse(p.read_text(encoding='utf-8-sig'))
write_json(OUT/'source-semantics.json',{'official_url':'https://tushare.pro/document/2?doc_id=44','raw_ref':reference(dest),'contexts':contexts,'decr_oper_payable':'field name misleading: source label means operating RECEIVABLES decrease, not payabledecrease','cashminority':'subsidiaryminority payout subset of mixeddividendprofitinterest cash; difference stillincludesinterest/notparentordinarydividends','netacquisition':'netcash paid to obtain subsidiaries/business; not subtracting disposals, not investmentincome or grossM&Aconsideration; signedretained','workingcash':'three signed reported indirectadjustmentcomponents,notcompleteworkingcapital changeorclosedcashbridge','deferredtax':'signed reportedindirectadjustmentcomponents;netabsolute notgrossuncertainty ortaxcashsaving','sourcecalls_actual':len(read_json(OUT/'provider-cashcomponents-manifest-v2.json')['pages']),'vintage':'20261003 currentvendorreporttype1 notcertifiedfirstPIT','targets_generated':False,'returns_observed':False})
print('sourceaudit andsemantics complete',flush=True)
