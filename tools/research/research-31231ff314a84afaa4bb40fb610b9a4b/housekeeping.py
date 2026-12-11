"""Record owned local evidence paths; preserve them for parent acceptance."""
from common import *
from datetime import datetime,timezone
from quant_research.adapters.storage import read_json,write_json
from quant_research.continuity.session import load_session,reference
l=ledger();s,_,_=load_session(l);assert s['status']=='completed'
archive=read_json(REPORT/'receipts/archive.json')
roots=[OUT,Path(str(OUT)+'-readback'),Path(str(OUT)+'-final-readback'),Path(str(OUT)+'-delivery-stdout')]
write_json(REPORT/'housekeeping.json',{
 'run_id':RUN,'worktree':str(ROOT),'observed_at_utc':datetime.now(timezone.utc).isoformat(),
 'owned_paths':[{'path':str(p),'exists_at_observation':p.exists(),'purpose':purpose}for p,purpose in zip(roots,('Original sources, all role books, logs and diagnostics','Independent NAS whole-tree readback','Final stable completion independent readback; created at subsequent seal','Ended seal stdout and final Git delivery logs; created at subsequent delivery'))],
 'archive_readbacks':archive['readbacks'],'archive_ref':reference(REPORT/'receipts/archive.json'),
 'owned_worktree_preserved':True,'moved_or_deleted':[],
 'later_action':'Parent independently accepts, merges and preserves entire worktree; child does not move or delete it.',
 'shared_dependencies':['D:/git/quant-research/.venv','D:/git/quant-research/artifacts/round7-treasury/reference-matrix','Predecessor preserved worktrees and source SHA objects','Central NAS MySQL/object store'],
 'scope':'Only own worktree/run paths are temporary evidence; no cleanup of shared dependencies or other lanes.'})
print('FIRE76 owned local paths preserved and recorded',flush=True)
