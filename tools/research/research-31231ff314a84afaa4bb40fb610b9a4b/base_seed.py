from common import *
from quant_research.adapters.storage import RunStore,read_json,write_json,file_hash,canonical_hash
from quant_research.adapters.central import CentralStore
prior=Path('D:/quant-research-cleanup/20261002/fire-ten-rounds/quant-research-fire-ten-20261002-07/artifacts/research-sessions/research-4f336a16ee924bf885421c11ba8b3b7d/campaign/FIRE75-01/bank_fire_cashflow')
res=read_json(OUT/'history/previous/native/FIRE75-01/result.json');source=RunStore(prior.parent/'_accounts');dest=RunStore(OUT/'shared-accounts');s=CentralStore();rows=[]
for role,r in res['base_accounts'].items():
 if not role.startswith('base'):continue
 aid=r['account_id'];identity=r['identity'];assert canonical_hash(identity)==aid
 manifest=source.verify_account_files(aid,identity);mp=source.root/'accounts'/aid/'manifest.json';sha=file_hash(mp);assert sha==r['manifest_sha256'];assert file_hash(s.resolve(sha))==sha
 for table,ref in manifest['tables'].items():assert file_hash(s.resolve(ref['sha256']))==ref['sha256']
 dest.copy_account_from(source,aid,identity);dest.verify_account_files(aid,identity)
 rows.append({'role':role,'account_id':aid,'identity':identity,'source':str(source.root),'manifest_sha256':sha,'source_verified_in_nas':True,'copied_immutable':True,'computed':False})
 print('BASE IMMUTABLE CACHE SEED',role,aid,flush=True)
assert len(rows)==5
write_json(OUT/'base-cache-seed.json',{'rows':rows,'scope':'five actual dailyBase valid samecohort CNY1m accounts; seed only, future native identity must match; no old candidate or reference computed'})

