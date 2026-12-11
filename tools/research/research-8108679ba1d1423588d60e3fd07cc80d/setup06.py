from common import *
import json
s=(CODE/'provider.py').read_text(encoding='utf8')
a=s.index('CN,HK,');b=s.index('CLOCK=',a)
header="TEN,FIVE='511260.SH','511010.SH'\nKINDS=('shibor_directional_quadratic_variation',)\nSOURCE_CODES={KINDS[0]:(TEN,FIVE)}\nFOCUS={KINDS[0]:(TEN,FIVE)}\nROLES={KINDS[0]:('information','matched','parent','fixed','five','ten')}\nDYNAMIC={KINDS[0]:('information','matched','parent')}\nSTATIC={KINDS[0]:('fixed','five','ten')}\nREQUIRED={KINDS[0]:{r:({TEN:'new_trade',FIVE:'new_trade'} if r in DYNAMIC[KINDS[0]] else {TEN:'holding',FIVE:'holding'} if r=='fixed' else {FIVE if r=='five' else TEN:'holding'}) for r in ROLES[KINDS[0]]}}\n"
s=s[:a]+header+s[b:];a=s.index('def quadratic_weight');b=s.index('def make_panels',a)
body='''def directional_variation(values):
 q=[Decimal(str(v)) for v in values];require(all(v.is_finite() for v in q),'nonfinite rate Decimal');changes=[b-a for a,b in zip(q,q[1:])]
 up=sum((max(v,Decimal(0))**2 for v in changes),Decimal(0));down=sum((max(-v,Decimal(0))**2 for v in changes),Decimal(0))
 return up,down,q[-1]-q[0]

def source_signal(kind,date,panels,risk):
 z=known(panels['shibor'],date).tail(64)
 if len(z)!=64 or not fresh(z.iloc[-1],date,7) or not np.isfinite(z.rate_on).all():return False,{}, {'source_reason':'SHIBOR64_finite_age7'}
 up,down,net=directional_variation(z.rate_on);changes=np.diff(z.rate_on.to_numpy(float));recent=float(np.std(changes[-21:],ddof=1));prior=float(np.std(changes[:42],ddof=1))
 picks={'information':FIVE if up>down else TEN,'matched':FIVE if net>0 else TEN,'parent':FIVE if recent>prior else TEN}
 return True,picks,{'upward_quadratic_variation_pp2':str(up),'downward_quadratic_variation_pp2':str(down),'signed_net63_pp':str(net),'parent_recent21_std_pp':recent,'parent_prior42_std_pp':prior,'source_first_underlying':str(z.trade_date.iloc[0].date()),'source_last_underlying':str(z.trade_date.iloc[-1].date()),'source_available_at':str(z.available_at.iloc[-1]),'sign_rule':'original Decimal quotes; U=D TEN; source quote directions are not financing shocks'}

def generate(base,returns,observed,kind,role='information',panels=None):
 require(kind in KINDS and role in ROLES[kind],'unknown kind/role');out=base*0.;cols=list(base.columns);ix={c:i for i,c in enumerate(cols)};origin=None;pending=False;weights=None;adopted=None;metadata={};rows=[];panels=panels or {}
 for pos,date in enumerate(base.index):
  b=base.loc[date].to_numpy(float);risk=returns.loc[:date].tail(63).reindex(columns=cols);needed=set(SOURCE_CODES[kind])|set(base.columns[b>ZERO]);ready=len(risk)==63 and np.isfinite(risk.to_numpy()).all() and risk.loc[:,SOURCE_CODES[kind]].gt(-1).all().all() and observed.reindex(index=risk.index,columns=sorted(needed)).fillna(False).all().all();ready=bool(ready and panels['eligible'].reindex(index=[date],columns=sorted(needed)).fillna(False).iloc[0].all());sig={};meta={}
  if ready:ready,sig,meta=source_signal(kind,date,panels,risk)
  reset=origin is not None and (pos-origin)%20==0;row={'formation_date':date,'kind':kind,'role':role,'base_gross':float(b.sum()),'risk_ready':bool(ready),'base_fallback':not ready,'selected':'fallback','scheduled_reset':bool(reset),'origin_position':origin,**meta}
  if not ready:
   if reset:pending=True
   out.loc[date]=b;row.update(fallback_reason=meta.get('source_reason','risk_observation_or_formation_eligibility'),selection_updated=False,pending_selection=pending);rows.append(row);continue
  if origin is None:origin=pos;row['origin_position']=pos
  raw=b*0.;refresh=weights is None or reset or pending;fixed={'fixed':{TEN:.5,FIVE:.5},'five':{FIVE:1.},'ten':{TEN:1.}}
  if role in fixed:active=fixed[role];refresh=False
  else:
   if refresh:weights={sig[role]:1.}
   active=weights
  for c,w in active.items():raw[ix[c]]=w
  if refresh:adopted=date;metadata=meta.copy()
  cov=risk.cov().to_numpy(float);target,factor,ceiling=risk_cap(b,raw,cov);out.loc[date]=target;pending=False;row.update(selected='|'.join(sorted(c for c,w in active.items() if w>ZERO)),selection_updated=bool(refresh),raw_estimation_date=str(adopted.date()) if adopted is not None else None,adopted_estimation_metadata=json.dumps(metadata,sort_keys=True,default=str),raw_weights=json.dumps(active,sort_keys=True),raw_vs_base_l1=float(abs(raw-b).sum()),risk_scale=factor,base_variance=ceiling,final_variance=float(target@cov@target),target_gross=float(target.sum()),raw_gross=float(raw.sum()),pending_selection=False);rows.append(row)
 return out,pd.DataFrame(rows)

'''
s=s[:a]+body+s[b:];s=s.replace("for key in ('treasury','margin')","for key in ('shibor',)")
(CODE/'provider06.py').write_text(s,encoding='utf8',newline='\n')
s=(CODE/'common.py').read_text(encoding='utf8').replace("CODE/'provider.py'","CODE/'provider06.py'").replace("'aer254_frozen'","'aer254_06_frozen'");(CODE/'common06.py').write_text(s,encoding='utf8',newline='\n')
for n in ('probe.py','mechanism_audit.py','analyze.py','full_analysis.py','review_full.py','runner.py','multi_control_evaluation.py','freeze.py','qa_v2.py'):
 s=(CODE/n).read_text(encoding='utf8').replace('from common import','from common06 import').replace('frozen-designs.json','frozen-designs06.json').replace('current-source-bindings.json','current-source-bindings06.json').replace('private-role-map.json','private-role-map06.json')
 if n=='multi_control_evaluation.py':s=s.replace('from group_check import','from group_check06 import')
 if n=='runner.py':s=s.replace('from multi_control_evaluation import','from multi_control_evaluation06 import')
 if n=='probe.py':
  a=s.index(" if d['kind'] in P.KINDS[:2]:");b=s.index(' activity=',a)
  rep=''' old=load('aer253_unsigned_parent',ROOT/'tools/research/research-2850aedcad2d402aae2c9a8010c9a75d/provider.py');ok=old.KINDS[2];oldt,oldr=old.generate(base,returns,observed,ok,'information',panels);restricted=dict(panels);restricted['eligible']=panels['eligible'].copy();restricted['eligible'].loc[~receipts['parent'].risk_ready.to_numpy(),list(old.SOURCE_CODES[ok])]=False;same,sr=old.generate(base,returns,observed,ok,'information',restricted);gap=float((same-targets['parent']).abs().to_numpy().max());fullgap=float((oldt-targets['parent']).abs().to_numpy().max());pst=l.status()['state']['trials']['AER253-SHIBOR_QUOTE_VARIATION-DEVELOPMENT'];write_json(f/'original-parent-replay.json',{'original_provider_code_ref':ref(Path(old.__file__)),'original_registered_candidate_provider':pst['candidate'],'new_registered_control_provider':providers['parent'],'control_role':'parent','original_formula_under_shared_ready_max_target_gap':gap,'original_formula_under_shared_ready_exact_equal':same.equals(targets['parent']),'original_formula_under_shared_ready_allclose_1e12':gap<=1e-12,'original_complete_target_max_gap':fullgap,'original_complete_target_exact_equal':oldt.equals(targets['parent']),'original_ready_equals_new':oldr.risk_ready.reset_index(drop=True).equals(receipts['parent'].risk_ready.reset_index(drop=True)),'original_ready_days':int(oldr.risk_ready.sum()),'new_ready_days':len(ready),'full_provider_identity_equal':pst['candidate']==providers['parent'],'full_original_provider_prepare_executed':False,'scope':'Original unsigned21/42 code formula under shared64 sources/phase, full provider identity separate; old account not replayed.'});assert gap<=1e-12
'''
  s=s[:a]+rep+s[b:]
 if n=='analyze.py':
  a=s.index('NOTES=');b=s.index('assert set(NOTES)',a);s=s[:a]+"NOTES={P.KINDS[0]:'64已知国内20:00隔夜报价的63 Decimal变化，上/下平方变差pp²之大小排序，等平方/全零TEN；对同63净方向、原25303 unsigned21/42父和固定两债。报价方向构成不等观察融资冲击/真实久期，双方动态new_trade严格原资本及原账。'}\n"+s[b:]
  a=s.index('def judgment_change');b=s.index('def main(',a);s=s[:a]+"def judgment_change(kind,gaps,pp):\n g=gaps('matched');p=gaps('parent');return '原25303 unsigned波动胜旧21净方向但输TEN的历史判断保留。本轮方向平方构成相对同63净方向三景差'+'/'.join(pp(x) for x in g)+'、对原unsigned父'+'/'.join(pp(x) for x in p)+'；'+('两组均正则保留方向构成有限增量线索，仍需固定期限/TEN及风险解释' if all(x>0 for x in g+p) else '未同时胜两组，削弱该方向构成配置；不以资格未过替代经济正负判断')+'。'\n"+s[b:]
 if n=='review_full.py':s=s.replace("/'analyze.py'","/'analyze06.py'").replace("/'full_analysis.py'","/'full_analysis06.py'")
 if n=='freeze.py':
  s=s.replace('draft-definitions-v2.json','draft-definitions06.json').replace('plan-draft-v2.md','plan-draft-06.md').replace('plan-draft-v1.md','plan-draft-v2.md').replace('qa-before-first-account-v2.json','qa-before-06.json').replace('parent-direction-approval.json','parent-direction-approval06.json').replace('direction-and-scope.json','direction-and-scope06.json').replace("REPORT/'plan.md'","REPORT/'plan06.md'").replace("for k in ('treasury','margin')","for k in ('shibor',)").replace("item=f'AER254-{i:02d}'","item='AER254-06'").replace("CODE/'provider.py'","CODE/'provider06.py'").replace("CODE/'runner.py'","CODE/'runner06.py'")
  s=s.replace("('provider.py','group_check.py','analyze.py','mechanism_audit.py','multi_control_evaluation.py','test_boundaries.py','runner.py','review.py','common.py')","('provider06.py','group_check06.py','analyze06.py','mechanism_audit06.py','multi_control_evaluation06.py','test_boundaries06.py','runner06.py','review_full06.py','common06.py')")
  a=s.index("text+='\\n\\n");b=s.index('write_json(REPORT',a);s=s[:a]+"text+='\\n\\n父方向统一放行06；原01资本失败为零账户预筛不计N，06是不同经济问题，既有02至05冻结源码SHA保持。\\n';(REPORT/'plan06.md').write_text(text,encoding='utf8',newline='\\n')\n"+s[b:]
 if n=='qa_v2.py':s=s.replace('qa-before-first-account-v2','qa-before-06').replace("CODE/'test_boundaries.py'","CODE/'test_boundaries06.py'").replace("CODE/'analyze.py'","CODE/'analyze06.py'")
 outname={'review_full.py':'review_full06.py','qa_v2.py':'qa06.py'}.get(n,n.replace('.py','06.py'))
 (CODE/outname).write_text(s,encoding='utf8',newline='\n')
s=(CODE/'group_check.py').read_text(encoding='utf8').replace('from common import','from common06 import');a=s.index(' if kind==');b=s.index(' return ',a);s=s[:a]+" passed=positive==len(focus) and switches>0 and rawswitch>0\n"+s[b:];(CODE/'group_check06.py').write_text(s,encoding='utf8',newline='\n')
p=load('aer254_new06',CODE/'provider06.py');write_json(ART/'private-role-map06.json',{'roles':p.ROLES,'static':p.STATIC,'dynamic':p.DYNAMIC,'participation':p.REQUIRED,'analysis_kind_mapping':{p.KINDS[0]:'directional quadratic quote variation'},'per_role_empty_or_holding_reasons':{p.KINDS[0]:{r:'Dynamic bothbonds new_trade; static holding. Signednewbuy/delayheld and dominant switch for candidate, unchanged hard capital.' for r in p.ROLES[p.KINDS[0]]}}})
v=read_json(ART/'replacement-draft-06.json');write_json(ART/'draft-definitions06.json',{'definitions':[v['definition']],'source_refs':v['source_history_refs']})
write_json(REPORT/'receipts/parent-direction-approval06.json',{'parent':'/root','approval':'06 exact formula approved freeze then capital/target; original02-05/QA sourcebytes retained; U=D TEN and original unsigned std; firstfull02 parentread before03','draft_ref':ref(REPORT/'plan-draft-06.md'),'06_targets_or_returns_before_approval':False})
print('Added independent06 code; preserved existing frozen code/02-05 plans; no06 targets/accounts executed.')
