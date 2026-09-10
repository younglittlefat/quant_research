"""Append the supported consolidated-capital source without altering old versions."""
from pathlib import Path
import shutil
from quant_research.adapters.storage import Snapshot,read_json,write_json,file_hash

ROOT=Path(__file__).resolve().parents[1]
old=Snapshot(ROOT/'artifacts/snapshots-fsta-v3/fsta')
extra=ROOT/'artifacts/fsta-preparation/supplements'
ref=read_json(extra/'manifest.json')['entries']['balance_sheet']
assert file_hash(extra/ref['file'])==ref['sha256']
dest=ROOT/'artifacts/snapshots-fsta-v4/fsta'
if (dest/'manifest.json').exists():
    print('Verified final snapshot',Snapshot(dest).identity)
else:
    dest.mkdir(parents=True,exist_ok=True)
    entries=dict(old.manifest['entries'])
    for name,item in entries.items():shutil.copy2(old.root/item['file'],dest/item['file'])
    shutil.copy2(extra/ref['file'],dest/ref['file']);entries['balance_sheet']=ref
    write_json(dest/'manifest.json',{**old.manifest,'entries':entries,'parent_snapshot':old.identity,
               'capital_source':'Explicit consolidated assets/(assets-liabilities); fina_indicator assets_to_eqt unavailable for non-bank names; no zero imputation.'})
    print('Final snapshot',Snapshot(dest).identity)
