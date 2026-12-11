"""Correct 07 register IDs before any target/return probe; retain frozen v1 bytes."""
from pathlib import Path
from quant_research.adapters.storage import read_json, write_json
from quant_research.continuity import session
ROOT=Path.cwd().resolve()
RUN='research-d3d9395c5cd140eb8cfba68941b49a0e'
ART=ROOT/'artifacts/research-sessions'/RUN
F=ART/'candidates/AER243-07'
old_id='AER243-EQUITY_BOND_HEDGE_TENOR-DEVELOPMENT'
new_id='AER243-EQUITY_BOND_HEDGE_TENOR_LOW_EQUITY-DEVELOPMENT'
old_d='aer243-equity-bond-hedge-tenor-same-risk'
new_d='aer243-equity-bond-hedge-tenor-low-equity-same-risk'
files=[(F/'probe-plan.json',F/'probe-plan-frozen-id-v1.json'),(F/'direction-input.json',F/'direction-frozen-id-v1.json'),(ART/'frozen-design-07.json',ART/'frozen-design-07-id-v1.json')]
for src,dst in files:
    assert not dst.exists()
    dst.write_bytes(src.read_bytes())
plan=read_json(F/'probe-plan.json'); assert plan['trial_id']==old_id and plan['direction_id']==old_d
plan['trial_id']=new_id; plan['direction_id']=new_d
plan['experiment']['formula_key']='aer243_equity_bond_hedge_tenor_low_equity_frozen_v1'
plan['pre_target_identity_correction_ref']=session.reference(F/'probe-plan-frozen-id-v1.json')
write_json(F/'probe-plan.json',plan)
direction=read_json(F/'direction-input.json'); assert direction['direction_id']==old_d
direction['direction_id']=new_d
write_json(F/'direction-input.json',direction)
frozen=read_json(ART/'frozen-design-07.json'); assert frozen['trial_id']==old_id
frozen.update(trial_id=new_id,direction_id=new_d,probe_plan_ref=session.reference(F/'probe-plan.json'),
              pre_target_identity_correction={'reason':'07 is low-equity feasibility parameter revision of 06; unique central IDs required; zero 07 target/account inspection before this correction.',
                                              'original_refs':[session.reference(dst) for _,dst in files]})
write_json(ART/'frozen-design-07.json',frozen)
print({'corrected_trial_id':new_id,'originals_preserved':len(files)})