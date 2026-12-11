from common import *
import json
mapping=read_json(ART/'private-role-map.json');P=provider();mapping['previous_ref']=ref(ART/'private-role-map.json');mapping['static']={P.KINDS[0]:['fixed_cn','ten'],P.KINDS[1]:['fixed','ten','gold'],P.KINDS[2]:['fixed','cn','mid','ten'],P.KINDS[3]:['fixed','cn','ten','gold'],P.KINDS[4]:['fixed','gold','energy','ten']}
for k,roles in P.ROLES.items():assert k in mapping['static'] and all(r in roles for r in mapping['static'][k]) and set(mapping['required'][k])==set(roles)
write_json(ART/'private-role-map-v2.json',mapping)
s=(CODE/'analyze.py').read_text(encoding='utf8').replace("ART/'private-role-map.json'","ART/'private-role-map-v2.json'")
s=s.replace("if D['kind']==P.KINDS[2]:assert state['unordered_selection_changes_between_ready_dates']>0,'rotation did not occur'", "if D['kind']==P.KINDS[2]:\n  assert state['unordered_selection_changes_between_ready_dates']>0,'rotation did not occur'\n  for scenario in ('normal','cost','delay'):\n   z=native['information:'+scenario]\n   assert all(z['sources'][c]['new_signal_buy_orders']>0 and z['sources'][c]['positive_holding_days']>0 for c in (P.CN,P.MID)),'both rotation legs need real newbuy andholding'\n   assert z['source_ready_execution_mechanism_dominant']['switches_between_positive_dates']>0,'no actual dominant rotation'")
(CODE/'analyze_v2.py').write_text(s,encoding='utf8',newline='\n')
s=(ROOT/'tools/research/research-387e53713dad4626bacb5eada2bcceba/probe.py').read_text(encoding='utf8');s=s.replace("import numpy as np,pandas as pd,json", "import numpy as np,pandas as pd,json,sys")
s=s.replace(" for d in defs['definitions']:", " for d in [defs['definitions'][int(sys.argv[1])-1]]:")
a=s.index("  if d['kind']==P.KINDS[3]:");b=s.index("  activity=",a)
s=s[:a]+'''  if d['kind']==P.KINDS[1]:
   old=load('aer248_exact',ROOT/'tools/research/research-e87a2cf51dde4757a8f79d6aca273019/provider.py');oldt,oldr=old.generate(base,returns,observed,'crossasset_erc','information',panels);gap=float((oldt-targets['matched']).abs().to_numpy().max());write_json(f/'exact-original-parent-replay.json',{'old_provider_ref':ref(Path(old.__file__)),'maximum_absolute_target_gap':gap,'exact_equal':oldt.equals(targets['matched']),'same_ready':oldr.base_fallback.equals(receipts['matched'].base_fallback),'accounts_run':0});assert oldt.equals(targets['matched']) and oldr.base_fallback.equals(receipts['matched'].base_fallback),(d['item_id'],gap,'original ERC replay')
  if d['kind']==P.KINDS[0]:assert targets['matched'].equals(base),'matched must exact daily Base'
  ready=receipts['information'].loc[receipts['information'].risk_ready]
  if d['kind'] in (P.KINDS[1],P.KINDS[3],P.KINDS[4]):assert ready.raw_weights.nunique()>1 and ready.raw_weights.map(lambda z:len(json.loads(z))).ge(2).any(),'no real optimized multileg budget'
  if d['kind']==P.KINDS[2]:assert ready.selected.nunique()==2 and max(0,ready.selected.ne(ready.selected.shift()).sum()-1)>0,'no real optional rotation'
''' +s[b:]
s=s.replace("plan['data_refs'] += [ref(f/'target-probe.json')", "plan['data_refs'] += [ref(ART/'private-role-map-v2.json'),ref(CODE/'analyze_v2.py'),ref(f/'target-probe.json')")
s=s.replace("ART/'target-audit-full.json'", "ART/('target-audit-'+sys.argv[1]+'.json')").replace("REPORT/'receipts/target-audit-summary.json'", "REPORT/'receipts'/('target-audit-'+sys.argv[1]+'.json')")
(CODE/'probe.py').write_text(s,encoding='utf8',newline='\n')
write_json(REPORT/'receipts/preaccount-role-map-correction.json',{'original_frozen_map':ref(ART/'private-role-map.json'),'corrected_map':ref(ART/'private-role-map-v2.json'),'original_frozen_analyze':ref(CODE/'analyze.py'),'actual_analysis':ref(CODE/'analyze_v2.py'),'change':'Add absent staticrole lookup and exact bothleg actual rotation checks. Economic formulas/targets/native accounts unchanged; all previous frozen originalbytes retained. Before first target/account.'})
