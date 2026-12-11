from pathlib import Path
from types import SimpleNamespace
import json
from quant_research.adapters.storage_cli import dispatch
from quant_research.adapters.storage import read_json
from quant_research.continuity.central_ledger import MySQLResearchLedger
ROOT=Path.cwd();RUN='research-3ca2a28961a14363ab020bab0fbc892d';ART=ROOT/'artifacts/research-sessions'/RUN
l=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT)
for slug,q in [('gold_bond_relative','518880 黄金 511260 固定国债 相对收益 趋势 切换'),('gold_bond_control','gold bond relative momentum fixed 511260 518880')]:
 p=ART/('history-'+slug+'.json')
 dispatch(SimpleNamespace(action='search',lane=l.central_lane,query=q,limit=15,run=None,out=p))
 x=read_json(p)
 print(slug,[(v.get('trial_id'),v.get('mechanism')) for v in (x.get('continuous') or {}).get('matches',[])],str(x.get('documents'))[:600])
