from pathlib import Path
from quant_research.adapters.storage import read_json,write_json
from quant_research.continuity import session
root=Path.cwd().resolve();run='research-1a74de7e680c4d6797bff8270c237f8c';art=root/'artifacts/research-sessions'/run;report=root/'reports'/run;code=root/'tools/research'/run
old=read_json(art/'frozen-designs.json');extension=read_json(art/'frozen-extension.json')
active=[old['definitions'][0],old['definitions'][4]]+extension['definitions']
assert [d['item_id'] for d in active]==['AER223-01','AER223-05','AER223-06','AER223-07','AER223-08']
clarify=session.reference(report/'pre-return-clarification.md')
for d in active:
 folder=art/'candidates'/d['item_id'];plan=read_json(folder/'plan-input.json')
 actual=code/('probe_extension.py' if int(d['item_id'][-2:])>=6 else ('probe_fifth.py' if d['item_id']=='AER223-05' else 'probe.py'))
 for ref in (clarify,session.reference(actual)):
  if ref not in plan['data_refs']:plan['data_refs'].append(ref)
 write_json(folder/'plan-input.json',plan)
write_json(art/'active-designs.json',{'definitions':active,'original_ref':session.reference(art/'frozen-designs.json'),'extension_ref':session.reference(art/'frozen-extension.json'),'capital_failure_ref':session.reference(art/'pre-return-capital-failures.json'),'clarification_ref':clarify,'selection_before_candidate_returns':True})
print([d['item_id'] for d in active])