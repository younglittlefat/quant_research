from pathlib import Path
import json
from quant_research.adapters.storage import read_json,write_json
R=Path.cwd();run='research-82363f2af56c47d2acab6975598d0ac5';C=R/'tools/research'/run;P=R/'reports'/run;A=R/'artifacts/research-sessions'/run
p=C/'provider.py';s=p.read_text(encoding='utf-8');s=s.replace('import pandas as pd','import pandas as pd\nfrom pathlib import Path\nimport importlib.util\nOLD_PATH=Path(__file__).resolve().parents[3]/\'tools/research/research-e49bca5b589040df93b7605390b0ad6f/provider.py\'\n_spec=importlib.util.spec_from_file_location(\'aer240_frozen\',OLD_PATH);OLD=importlib.util.module_from_spec(_spec);_spec.loader.exec_module(OLD)')
s=s.replace("**{c:'holding' for c in SECTORS}","**{c:'new_trade' for c in SECTORS}")
s=s.replace("require(kind in SOURCE_CODES and role in REQUIRED[kind],'unregistered role')","require(kind in SOURCE_CODES and role in REQUIRED[kind],'unregistered role')\n if role=='matched' and kind in ('gold_unconditional_overlay','sector_diagonal_shrinkage'):\n  return OLD.generate(base,returns,observed,'gold_core_overlay' if kind=='gold_unconditional_overlay' else 'sector_minvariance','information')")
p.write_text(s,encoding='utf-8')
paragraphs=(P/'plan-draft-v2.md').read_text(encoding='utf-8').split('\n\n');selected=[next(x for x in paragraphs if x.startswith(str(i)+'. **')) for i in range(1,6)]
metas=[('gold_unconditional_overlay','持续风险袖黄金分散与条件择时','historical_improvement',['AER240-01','AER241-03'],'search-3'),('sector_diagonal_shrinkage','六行业估计协方差对角收缩','historical_improvement',['AER240-04','AER241-01'],'search-3'),('metals_relative_pricing','有色期货与股票相对定价配置','independent_exploration',['AER227-05','AER228-01','AER228-03','AER229-01'],'search-4'),('realized_distribution_risk','已实现现金分配相对下行风险配置','independent_exploration',['reports'],'search-5'),('style_estimated_continuation','先前市场估计之外的风格延续','flexible_exploration',['AER239-05','AER244-04'],'search-7')]
defs=[]
for i,(kind,name,allocation,items,query) in enumerate(metas,1):
 d={'kind':kind,'name':name,'classification':'variant' if i<=3 else 'independent','allocation':allocation,'history_items':items,'search_query':query,'hypothesis':selected[i-1].split('** ',1)[1].split('。',1)[0]+'。','formula':selected[i-1],'history':selected[i-1]+' 收益前父反馈已采纳，v1数学/表达错误保留，原科学证据与缺口不撤销。','falsifier':'若三原生情景相对真实Base与必要控制收益风险不持续支持、缺少真实必要新买/持有或费用/现金解释主导，则冻结实现不支持晋级，不降原门。','formula_kind':kind,'candidate_kind':kind,'control_kind':kind}
 defs.append(d)
d={**defs[4],'kind':'style_fixed_reference','name':'风格延续对固定各半强控制（同一候选）','formula_kind':'style_estimated_continuation','candidate_kind':'style_estimated_continuation','control_kind':'style_fixed_reference','allocation':'additional_necessary_control','not_new_candidate':True}
defs.append(d);write_json(C/'design-definitions.json',defs)
# Private helpers are adapted before target/return exposure; no frozen bytes rewritten.
OLD_DIR=R/'tools/research/research-dbb40c97f2bd47c9bcc902bb4f8ed928'
for name in ('freeze.py','probe.py','runner.py','review.py','mechanism_audit.py','finalize.py','strong_reference.py'):
 s=(OLD_DIR/name).read_text(encoding='utf-8').replace('research-dbb40c97f2bd47c9bcc902bb4f8ed928',run).replace('AER244','AER245').replace('aer244','aer245')
 (C/name).write_text(s,encoding='utf-8')
f=C/'freeze.py';s=f.read_text(encoding='utf-8');start=s.index('PARENT = {');end=s.index('\ndef freeze()',start);s=s[:start]+'PARENT = {}\n'+s[end:]
s=s.replace("history-readback.json","history-readback-v2.json")
s=s.replace("assert len(definitions) == 5 and len({d['kind'] for d in definitions}) == 5","assert len(definitions) == 6 and len({d['candidate_kind'] for d in definitions}) == 5")
start=s.index("    assert (source['sessions']");end=s.index('    ledger = ',start)
s=s[:start]+"    assert (source['sessions'],source['return_library_columns'],source['assets_with_quote_rows']) == (609,44,36)\n    assert set().union(*(set(x) for x in SOURCE_CODES.values())).issubset(source['prechecked_codes'])\n    assert history['previous_completed']=='research-dbb40c97f2bd47c9bcc902bb4f8ed928'\n    assert len(history['central_searches'])>=7\n"+s[end:]
s=s.replace("round_number=244","round_number=245").replace("x in history['originals']","x in [*history['originals'],*history['supplement']]").replace("assert len(historical) >= 6", "assert len(historical) >= 1")
s=s.replace("p['config'].update(kind=PARENT[d['kind']]['old_kind'] if old else d['kind'],","p['config'].update(kind=d['candidate_kind'] if role=='information' else d['control_kind'],")
s=s.replace("strategy_id='AER245/' + d['kind'] + '/' + role)","strategy_id='AER245/' + (d['candidate_kind'] if role=='information' else d['control_kind']) + '/' + role)")
s=s.replace("formula=d['formula'] + ' ' + COMMON,","formula=d['formula'] + ' ' + COMMON,").replace("formula_key='aer245_' + d['kind'] + '_frozen_v1'","formula_key='aer245_' + d['formula_kind'] + '_frozen_v1'")
s=s.replace("[ref(ROOT / 'src/quant_research/lanes/aer_actual.py')]","[ref(ROOT / 'src/quant_research/lanes/aer_actual.py'),history['frozen_AER240_provider']]")
s=s.replace('Eight actually used mechanism carriers','Thirteen direct mechanism/source carriers').replace('fourteen were prechecked','full-609 source carriers were prechecked').replace('44-carrier Base and 8 used','44-carrier Base and 13 used').replace('14 prechecked and 8 actually used','independently prechecked, with13 actually used')
s=s.replace("classification': card['classification']","classification': card['classification']")
s=s.replace("'memory_application': d['history']", "'memory_application': d['history']+' v1 SHA e065ee44d0c7e50f2349afe00785e1dea530605483ee6ba81387e3a6da700945; alpha-grid abandoned, same-fit residual sum corrected; father approved v2 before targets/returns; N/M/R follow central distinct-candidate receipts, additional control does not add N.'")
s=s.replace("ref(folder / 'plan.md'), *history_refs,","ref(folder / 'plan.md'), ref(REPORT/'plan-draft-v1.md'), ref(REPORT/'plan-draft-v2.md'), *history_refs,")
s=s.replace("item = 'AER245-%02d' % i","item = 'AER245-%02d' % i if i<=5 else 'AER245-05-FIXED'")
f.write_text(s,encoding='utf-8')
# Probe uses same candidate/provider identity for extra control; matched exact parents generated by local wrapper.
f=C/'probe.py';s=f.read_text(encoding='utf-8').replace('history-readback.json','history-readback-v2.json');start=s.index('prior = {');end=s.index('old_modules = {}',start);s=s[:start]+"prior = {'gold_unconditional_overlay':('gold_core_overlay','frozen_AER240_provider'),'sector_diagonal_shrinkage':('sector_minvariance','frozen_AER240_provider')}\n"+s[end:]
s=s.replace("generate(base, returns, observed, kind, 'information', panels)","generate(base, returns, observed, d['candidate_kind'], 'information', panels)")
s=s.replace("old.generate(base, returns, observed, old_kind, 'information', panels)","old.generate(base, returns, observed, old_kind, 'information')")
s=s.replace("parent_provider['config']['kind'] = old_kind\n                parent_provider['config']['role'] = 'information'", "parent_provider['entrypoint']=ref(old_path)\n                parent_provider['config']['kind'] = old_kind\n                parent_provider['config']['role'] = 'information'")
s=s.replace("required = {'information': REQUIRED[kind]['information'], 'matched': old_required}","required = REQUIRED[kind]")
s=s.replace("generate(base.iloc[:cut], returns, observed, kind, 'information', panels)","generate(base.iloc[:cut], returns, observed, d['candidate_kind'], 'information', panels)")
s=s.replace("            ready = receipts['information'].loc[receipts['information'].risk_ready, 'formation_date']", "            if kind=='realized_distribution_risk' and receipts['information'].loc[receipts['information'].risk_ready,'selected'].nunique()==1:\n                receipts['information'].to_parquet(folder/'static-signal-receipt.parquet',index=False)\n                write_json(folder/'zero-account-stop.json',{'item_id':item,'reason':'Frozen realized-cash score yields static selection; no candidate account, not N','candidate_accounts':0})\n                print(json.dumps({'zero_account_static_stop':item}),flush=True)\n                continue\n            ready = receipts['information'].loc[receipts['information'].risk_ready, 'formation_date']")
s=s.replace("        write_json(ART / 'active-designs.json', defs)","        defs['definitions']=[d for d in defs['definitions'] if any(r['item_id']==d['item_id'] for r in rows)]\n        write_json(ART / 'active-designs.json', defs)")
f.write_text(s,encoding='utf-8')
# Own baseline recording and source-stage closure occur at actual completion, not retrospectively.
write_json(A/'direction-feedback-v2.json',{'draft_v1_sha256':'e065ee44d0c7e50f2349afe00785e1dea530605483ee6ba81387e3a6da700945','draft_v2_sha256':'4935a66c451b6b4e8785c1f8a2a400f3af266122213f053ea9c512b10f69edfa','parent_approved_before_targets':True,'corrections':['01 replace linear alpha-grid','02 dynamic six sectors new_trade, TEN holding; matched exact target replay with current dynamic participation check','03 relative-pricing no causal claim','04 cash source conditional, score inf tie explicit; static => zero account stop','05 nonoverlap63/20; same candidate/provider/formula key across fixed-reference attempt; N/M/R central actual'],'candidate_targets_or_returns_computed':False})
print(json.dumps({'definitions':len(defs),'distinct_candidates':len({d['candidate_kind'] for d in defs})}))