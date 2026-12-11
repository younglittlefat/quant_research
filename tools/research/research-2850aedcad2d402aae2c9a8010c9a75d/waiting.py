from common import *
import json
l=MySQLResearchLedger(LANE,workspace=ROOT)
a=session.stage_session(l,span_id=read_json(ART/'reading-span.json')['span_id']);write_json(ART/'reading-span-closed.json',a)
s=session.stage_session(l,phase='waiting_parent_direction_and_independent_schema_preparation');write_json(ART/'waiting-span.json',s);print(json.dumps({'closed':a,'started':s},ensure_ascii=False))