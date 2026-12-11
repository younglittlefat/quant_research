from common import *
import shutil
p=CODE/'provider.py';shutil.copyfile(p,CODE/'provider-rejected01-v1.py');write_json(ART/'rejected01-code-preservation.json',{'source_ref':ref(p),'preserved_ref':ref(CODE/'provider-rejected01-v1.py'),'candidate_targets':0,'reason':'parent rejected fixed-cadence mechanism before targets'})
s=p.read_text(encoding='utf-8-sig')
s=s.replace("CN,BROAD,TEN,FIVE,GOLD=", "SEMI='512480.SH'\nCN,BROAD,TEN,FIVE,GOLD=").replace("'base_adoption_batch'","'semiconductor_regional_share'").replace("KINDS[0]:(TEN,)","KINDS[0]:(SEMI,TEN)").replace("KINDS[0]:('159920.SZ','510300.SH','510500.SH','510880.SH','511260.SH','512100.SH','513100.SH','513500.SH','515000.SH')","KINDS[0]:(SEMI,)").replace("KINDS[0]:('information','matched','slow','cn','ten')","KINDS[0]:('information','matched','fixed','ten')").replace("KINDS[0]:('cn','ten')","KINDS[0]:('fixed','ten')").replace("KINDS[0]:('information','matched','slow')","KINDS[0]:('information','matched')").replace("REQUIRED[KINDS[0]]['cn']={BROAD:'holding'}","for r in ('information','matched'):REQUIRED[KINDS[0]][r]={SEMI:'new_trade',TEN:'holding'}\nREQUIRED[KINDS[0]]['fixed']={SEMI:'holding',TEN:'holding'}")
s=s.replace(" if kind==KINDS[0]:return True,{},{}",''' if kind==KINDS[0]:
  cutoff=CLOCK.at(pd.DatetimeIndex([date]))[0];visible=[x for x in panels['semiconductor'] if pd.Timestamp(x['available_at'])<=cutoff]
  if not visible:return False,{}, {'source_reason':'no_known_semiconductor_month'}
  cur=max(visible,key=lambda x:x['period']);prior=next((x for x in visible if x['period']==str(pd.Period(cur['period'],freq='M')-1)),None)
  if prior is None:return False,{}, {'source_reason':'consecutive_known_semiconductor_month_missing'}
  vals=[float(x['values'][f]) for x in (cur,prior) for f in ('china','worldwide')]
  if not np.isfinite(vals).all() or min(vals)<=0 or vals[0]>vals[1] or vals[2]>vals[3]:return False,{}, {'source_reason':'positive_regional_total_denominator'}
  delta=vals[0]/vals[1]-vals[2]/vals[3];world=vals[1]-vals[3]
  return True,{'information':{SEMI:float(delta>0)},'matched':{SEMI:float(world>0)}},{'china_share_fraction':vals[0]/vals[1],'prior_china_share_fraction':vals[2]/vals[3],'china_share_change_fraction':delta,'worldwide_change_billions':world,'source_period':cur['period'],'prior_period':prior['period'],'source_sha256':cur['source_sha256'],'prior_sha256':prior['source_sha256'],'source_available_at':cur['available_at'],'prior_available_at':prior['available_at'],'source_age_days':(cutoff-pd.Timestamp(cur['available_at'])).total_seconds()/86400,'prior_source_age_days':(cutoff-pd.Timestamp(prior['available_at'])).total_seconds()/86400}''')
s=s.replace("  if kind==KINDS[0]:seen|=set(base.columns[b>ZERO]);needed|=seen\n",'').replace("  stride=60 if kind==KINDS[0] and role=='slow' else 20;reset=", "  stride=20;reset=")
a=s.index("  if kind==KINDS[0]:\n   fixed=");z=s.index("  elif kind==KINDS[1]:",a)
s=s[:a]+'''  if kind==KINDS[0]:
   fixed={'ten':{TEN:1.}}
   fraction=.5 if role=='fixed' else sig[role][SEMI] if role!='ten' else 0.
   if role!='ten':
    weights={c:float(.8*b[ix[c]]) for c in cols if b[ix[c]]>ZERO};weights[SEMI]=weights.get(SEMI,0.)+.2*b.sum()*fraction;weights[TEN]=weights.get(TEN,0.)+.2*b.sum()*(1-fraction);refresh=True
'''+s[z:]
s=s.replace("selection='|'.join(sorted(c for c,w in active.items() if w>ZERO));row.update", "selection=('semi' if fraction>0 else 'ten') if kind==KINDS[0] and role!='ten' else '|'.join(sorted(c for c,w in active.items() if w>ZERO));row.update")
s=s.replace(" for key in ('shibor','shares'):p[key]=source_frame(pd.read_parquet(verify_ref(config[key+'_ref'],workspace)))", " for key in ('shibor','shares'):p[key]=source_frame(pd.read_parquet(verify_ref(config[key+'_ref'],workspace)))\n from quant_research.adapters.storage import read_json\n p['semiconductor']=read_json(verify_ref(config['semiconductor_ref'],workspace))['records']")
p.write_text(s,encoding='utf8',newline='\n')
p=CODE/'group_check.py';s=p.read_text(encoding='utf8');s=s.replace(" if kind==P.KINDS[0]:ready=ready.loc[ready.raw_vs_base_l1.fillna(0).gt(1e-12)]\n",'').replace(" if kind==P.KINDS[0]:passed=len(dates)>0 and len(buys)>0 and held.trade_date.nunique()>0 and rawmaps>1", " if kind==P.KINDS[0]:passed=len(buys)>0 and held.trade_date.nunique()>0 and rawswitch>0 and presence_switch>0").replace('wholeBase batching changedraw buys/holds/maps','semiconductor regional-share onoff raw/actualpresence');p.write_text(s,encoding='utf8',newline='\n')
p=CODE/'analyze.py';s=p.read_text(encoding='utf8');old=s[s.index("P.KINDS[0]:"):s.index(",P.KINDS[1]:")];s=s.replace(old,"P.KINDS[0]:'同报告China/worldwide名义3MMA销售份额相邻月变化；对全球增减原式与p=.5固定Base叠加/TEN。每T raw=.8Base+.2BaseGross袖整笔联合cap，地区销售不等公司收入/终端需求。'");p.write_text(s,encoding='utf8',newline='\n')
print('replacement provider preserved and updated without generating targets')
