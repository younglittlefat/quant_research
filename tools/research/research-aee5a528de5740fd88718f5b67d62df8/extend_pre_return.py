from pathlib import Path
import json
from quant_research.adapters.storage import read_json,write_json
ROOT=Path.cwd().resolve();RUN='research-aee5a528de5740fd88718f5b67d62df8';CODE=ROOT/'tools/research'/RUN
text=(CODE/'provider.py').read_text(encoding='utf-8');text=text.replace(" 'downside_quiet':", " 'opportunity_quiet':{'information':{EQ_A:'new_trade',BOND:'new_trade'},'matched':{EQ_A:'new_trade',BOND:'new_trade'}},\n 'downside_quiet':",1)
anchor="  elif kind=='friction_leader':"
branch="""  elif kind=='opportunity_quiet':
   x=r[EQ_A].tail(20);trend=float((1+x).prod()-1);bond_return=float((1+r[BOND].tail(20)).prod()-1)
   calm=float(x.std())<=float(sd[EQ_A]) and trend>0
   selected=EQ_A if calm and trend>bond_return else BOND;parent=EQ_A if calm else BOND
   allocations={'information':{selected:1.},'matched':{parent:1.}}
   row.update(trend20=trend,bond_return20=bond_return,quiet=bool(calm),selected=selected,parent=parent)
"""
assert anchor in text;text=text.replace(anchor,branch+anchor);(CODE/'provider_extension.py').write_text(text,encoding='utf-8')
definition={'kind':'opportunity_quiet','name':'平静趋势须胜过可投资国债机会成本','allocation':'historical_improvement','hypothesis':'AER223-06 quiet trend produced negative absolute return while bond profit subsidized equity losses. The untested economic question is whether a merely positive quiet equity return is inferior to the contemporaneously investible bond; impose that opportunity-cost comparison within the exact parent.','formula':'For159915 last20 returns, parent equity iff compound return>0 and sd20<=sd63; otherwise511260. Candidate additionally requires that equity20 compound return strictly exceed51126020 compound return. Full raw single-carrier switches; BaseGross and independently down-only BaseCov63 risk cap; no altered window or fitted hurdle.','history':'AER224-01 downside-asymmetry guard generated targets exactly equal to its direct quiet parent in the return-blind probe, so no account and no candidate count. AER223-06 remains the direct parent. AER221-02 previously used a63-day bond hurdle within multiasset inverse-volatility allocation; this is a20-day opportunity-cost condition of the existing quiet binary parent, not an adjacent-window rescue of that old strategy. Slot remains historical improvement, original01 retained.','falsifier':'Reject if the opportunity-cost filter does not actually change targets/fills or does not improve net normal/cost/delay and risk relative to the quiet parent and true Base.'}
write_json(CODE/'design-extension.json',[definition])
text=(CODE/'freeze.py').read_text(encoding='utf-8').replace('from provider import REQUIRED','from provider_extension import REQUIRED').replace("'design-definitions.json'","'design-extension.json'").replace("'frozen-designs.json'","'frozen-extension.json'").replace('enumerate(DEFS,1)','enumerate(DEFS,6)').replace("ref(CODE/'provider.py')","ref(CODE/'provider_extension.py')").replace("REPORT/'plan.md'","REPORT/'plan-extension.md'")
assert 'enumerate(DEFS,6)' in text
(CODE/'freeze_extension.py').write_text(text,encoding='utf-8')
text=(CODE/'probe.py').read_text(encoding='utf-8')
text=text.replace('assert diff>1e-6',"if diff<=1e-6:\n   dest=ART/'candidates'/d['item_id'];receipt.to_parquet(dest/'target-probe-receipt.parquet',index=False)\n   write_json(dest/'pre-return-no-difference.json',{'item_id':d['item_id'],'maximum_target_gap':diff,'native_candidate_accounts':0,'original_probe_ref':ref(CODE/'probe.py'),'reason':'Frozen downside-asymmetry gate does not remove any quiet-parent target in this observed cohort; prefilter only, not a complete candidate.'})\n   print(json.dumps({'item':d['item_id'],'prescreen':'no target difference','candidate_accounts':0}),flush=True)\n   continue")
text=text.replace("ref(CODE/'probe.py')", "ref(Path(__file__))")
(CODE/'probe_remaining.py').write_text(text,encoding='utf-8')
text=text.replace('from provider import generate,REQUIRED','from provider_extension import generate,REQUIRED').replace("'frozen-designs.json'","'frozen-extension.json'").replace("'actual-target-audit.json'","'actual-target-audit-extension.json'")
(CODE/'probe_extension.py').write_text(text,encoding='utf-8')
