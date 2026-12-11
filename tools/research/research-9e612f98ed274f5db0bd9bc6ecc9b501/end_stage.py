from common import *
from quant_research.adapters.storage import read_json,write_json
from quant_research.continuity.session import stage_session,record_review
from quant_research.core.experiment import canonical_hash
import argparse
p=argparse.ArgumentParser();p.add_argument('item');x=p.parse_args();l=ledger();src=REPORT/'receipts'/(x.item+'-stage.json');dest=REPORT/'receipts'/(x.item+'-stage-ended.json');assert not dest.exists()
z=stage_session(l,span_id=read_json(src)['span_id']);write_json(dest,z)
for a in z['alerts']:record_review(l,trigger=canonical_hash(a),reason='本项账户、源目标对齐及人读解释已完成，后续独立问题保持原冻结方案串行研究。',gap='后续未执行路径与最终独立核验/归档尚未完成，原PIT和未来确认缺口保持。',alternative='真实实施故障保全失败并只补受影响路径；不因耗时缩小五项或放宽资格。')
print(x.item,'actual comparison/review stage ended',flush=True)
