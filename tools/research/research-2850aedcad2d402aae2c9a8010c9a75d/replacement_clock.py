from common import *
l=MySQLResearchLedger(LANE,workspace=ROOT)
print(session.stage_session(l,span_id=read_json(ART/'waiting-span.json')['span_id']))
write_json(ART/'replacement-work-span.json',session.stage_session(l,phase='replacement_direction_and_source_work'))
write_json(ART/'waiting-transition-note.json',{'scope':'prior waiting span includes independent schema preparation and early replacement investigation; fine-grained transition unmeasured, no retroactive timestamps','new_work_start':'actual stage receipt time'})
