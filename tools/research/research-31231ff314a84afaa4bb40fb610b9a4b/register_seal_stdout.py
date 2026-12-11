"""Register the final seal's already-ended stdout outside sealed trees."""
from common import *
from quant_research.adapters.storage import read_json,write_json,file_hash
from quant_research.continuity.session import reference
import argparse
p=argparse.ArgumentParser();p.add_argument('path');x=p.parse_args();q=Path(x.path);assert q.is_file()and q.parent.name==RUN+'-delivery-stdout'
l=ledger();o=l.store.stage_object(q);l.store.register_objects([o]);assert file_hash(l.store.resolve(o['sha256']))==o['sha256'];z={'run_id':RUN,'ended_seal_stdout_ref':reference(q),'registered_object':o,'stable_seal_ref':reference(REPORT/'receipts/stable-completion-archive.json'),'scope':'Seal writer has ended; stdout registered/resolved separately from stable snapshot. This registration log is delivery metadata outside sealedtrees.'};dst=REPORT/'receipts/seal-stdout-archive.json';write_json(dst,z);o2=l.store.stage_object(dst);l.store.register_objects([o2]);assert file_hash(l.store.resolve(o2['sha256']))==o2['sha256'];print('FIRE76 ended seal stdout and linked receipt registered/resolved',flush=True)
