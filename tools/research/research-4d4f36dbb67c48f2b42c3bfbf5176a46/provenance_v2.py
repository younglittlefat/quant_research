from common import *
from quant_research.adapters.storage import read_json,write_json,file_hash
from quant_research.adapters.central import CentralStore
dst=Path(__file__).parent;s=CentralStore()
old=dst/'provenance.py';write_json(OUT/'provenance-v1-error.json',{'helper_ref':{'path':str(old),'sha256':file_hash(old)},'failure':'source_versions empty because actual old worktree path differs; no economic execution','repair':'resolve exact FIRE58 archive bundle member, preserving archived income-manifest hash'})
bundle=read_json(REPORT.parent/'research-eb07bfd254b7436fac6c1fef342cef2d/receipts/archive.json')['bundles']['artifacts']
manifest=read_json(s.resolve(bundle['sha256']));income_sha=manifest['files']['provider-income-manifest-v2.json']['sha256']
t=old.read_text(encoding='utf8');a=t.index("source='quant-research:");b=t.index(";cash,cr=annual(",a)
t=t[:a]+f"income,ir=annual('{income_sha}')"+t[b:]
# Execute the same source verification with an exact archive-derived identity.
exec(compile(t,str(dst/'provenance_v2.py'),'exec'))
