"""Register ended delivery logs after seal, not an active stream."""
from common import *
from quant_research.adapters.storage import write_json,file_hash
from quant_research.continuity.session import reference
import argparse
p=argparse.ArgumentParser();p.add_argument('--seal-stdout',required=True);p.add_argument('--seal-stderr',required=True);x=p.parse_args();l=ledger();directory=ROOT/'artifacts/research-sessions'/(RUN+'-delivery-stdout');objects=[]
excluded=[]
for f in sorted(directory.glob('*.txt')):
 if 'register_delivery_stdout'in f.name:excluded.append(str(f));continue
 o=l.store.stage_object(f);l.store.register_objects([o]);assert file_hash(l.store.resolve(o['sha256']))==o['sha256'];objects.append({'ref':reference(f),'object':o})
for f in (Path(x.seal_stdout),Path(x.seal_stderr)):assert f.parent==directory and f.is_file()
z={'run_id':RUN,'ended_logs':objects,'excluded_current_registration_streams':excluded,'ended_seal_stdout_ref':reference(Path(x.seal_stdout)),'ended_seal_stderr_ref':reference(Path(x.seal_stderr)),'stable_seal_ref':reference(REPORT/'receipts/stable-completion-archive.json'),'scope':'All earlier delivery writers including stable seal ended. This final registration stdout is metadata outside sealed trees, explicitly excluded while active; raw previous stdout/stderr individually SHA-resolved.'}
dest=REPORT/'receipts/ended-delivery-stdout-archive.json';write_json(dest,z);o=l.store.stage_object(dest);l.store.register_objects([o]);assert file_hash(l.store.resolve(o['sha256']))==o['sha256'];print('FIRE78 ended delivery/seal stdout+stderr registered/resolved',flush=True)
