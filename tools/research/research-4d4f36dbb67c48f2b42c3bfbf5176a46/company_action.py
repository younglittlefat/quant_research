"""Post-return attribution only. Download issuer originals and inspect immutable books."""
from common import *
from paths import result_path,account_cache
from quant_research.adapters.storage import read_json,write_json,file_hash
from quant_research.continuity.session import reference
from quant_research.adapters.storage_cli import dispatch
from quant_research.adapters.central import CentralStore
from types import SimpleNamespace
import urllib.request,pandas as pd
from datetime import datetime,timezone

folder=OUT/'company-action-originals';folder.mkdir(parents=True,exist_ok=True)
urls={
 '601028-cash-option-20250417':'https://static.cninfo.com.cn/finalpage/2025-04-17/1223108413.PDF',
 '601028-clearing-notice-20250426':'https://static.cninfo.com.cn/finalpage/2025-04-26/1223306061.PDF',
 '002013-merger-option-20230206':'https://disc.static.szse.cn/disc/disk03/finalpage/2023-02-06/78e4e544-0d51-49f2-9818-3bfab56b7440.PDF',
 '002013-termination-application-20230302':'https://disc.static.szse.cn/download/disc/disk03/finalpage/2023-03-02/5f1abb60-e2a9-464c-aadb-754d7bf5654f.PDF'}
originals=[]
for name,url in urls.items():
    p=folder/(name+'.pdf')
    with urllib.request.urlopen(url,timeout=45) as r:content=r.read();status=r.status
    assert content[:4]==b'%PDF';assert not p.exists();p.write_bytes(content)
    originals.append({'url':url,'http_status':status,'original_ref':reference(p),'received_at_utc':datetime.now(timezone.utc).isoformat()})
    print('issuer original',name,len(content),flush=True)
searches=[];store=CentralStore()
for code in ('601028','002013'):
    sp=folder/(code+'-exact-storage-search.json');dispatch(SimpleNamespace(action='search',query=code,lane='bank_fire_cashflow',run=None,limit=50,out=sp));s=read_json(sp);refs=[]
    for a in s['documents']['matches']:
        if 'review' not in a['path'] and 'company' not in a['path']:continue
        raw=store.object_path(a['sha256']);assert file_hash(raw)==a['sha256'];dp=folder/'history-readback'/a['sha256']/Path(a['path']).name;dp.parent.mkdir(parents=True,exist_ok=True);dp.write_bytes(raw.read_bytes());refs.append(reference(dp))
    searches.append({'code':code,'search_ref':reference(sp),'originals_read':refs,'bounded_no_hit_does_not_prove_absence':True})
notice={'601028.SH':{'nature':'Voluntary delisting with active cash-option application, not share swap.','facts':'Issuer 2025-031 pages1-2: price13.20, record2025-04-16, apply2025-04-17..23 via exchange sell application, restricted/right-constrained shares excluded; page5 halt2025-03-27. Issuer2025-038:448882715 valid applications and funding remitted; clearing transfer pending as of2025-04-26.','account_limit':'No native 706097 cash-option application/settlement evidence. Public aggregate disclosure does not identify this frozen account.'},'002013.SZ':{'nature':'Share-exchange absorption into AVIC electronics; qualifying dissenters cash option, otherwise mandatory stock conversion per issuer.','facts':'Issuer2023-020 pp1-2: haltfrom2023-02-08,lasttrade2023-02-07; cash option limited to qualifying dissenting continuous holders with valid application, otherwise converted into acquirer shares. Issuer2023-031 p1 explicitly warns temporary unreflected market value during conversion then acquirer value.','account_limit':'Native stock-dividend cash actions do not supply actual successor allocation/date/account identity mapping. Zero mark is not legal loss100%.'}}
for item in ('FIRE73-04','FIRE73-05'):
    r=read_json(result_path(item));cache=account_cache(item);rows={}
    for role,a in {**r['accounts'],**r['base_accounts']}.items():
        t,_=cache.load_account(a['account_id'],a['identity'],required=True);po=t['positions'];z=po[po.position_after.gt(0)&po.market_value.eq(0)];codes=sorted(z.ts_code.unique());o=t['orders'];ca=t['corporate_actions'];entries={}
        for code in codes:
            pc=po[po.ts_code.eq(code)];zc=z[z.ts_code.eq(code)];oc=o[o.ts_code.eq(code)];cs=ca[ca.ts_code.eq(code)] if len(ca) and 'ts_code' in ca else ca.iloc[:0]
            entries[code]={'zero_mark_rows':len(zc),'zero_mark_distinct_sessions':int(zc.trade_date.nunique()),'first_zero_date':str(zc.trade_date.min()),'last_zero_date':str(zc.trade_date.max()),'quantity_values':sorted(map(float,zc.position_after.unique())),'total_security_net_contribution_cny':float(pc.pnl_contribution_cny.sum()),'native_orders':oc.to_dict('records'),'native_actions':cs.to_dict('records')}
        if codes:rows[role]={'account_ref':a,'total_zero_positive_quantity_rows':len(z),'distinct_zero_mark_sessions':int(z.trade_date.nunique()),'by_code':entries}
    write_json(OUT/'analysis'/item/'company-action-note.json',{'created_at_utc':datetime.now(timezone.utc).isoformat(),'scope':'Post-return attribution, immutable accounts. Rows count code-session entries, not distinct trading sessions. No addback, forced exercise, deletion or replay. Native qualification retained but negative-control meaning qualified where reverse lacks rights settlement.','notice_originals':originals,'exact_history_searches':searches,'issuer_facts':notice,'affected_native_roles':rows})
    print(item,{role:(v['total_zero_positive_quantity_rows'],v['distinct_zero_mark_sessions'],{c:w['zero_mark_distinct_sessions'] for c,w in v['by_code'].items()}) for role,v in rows.items()},flush=True)
write_json(folder/'index.json',{'originals':originals,'searches':searches,'scope':'Public original PDFs and NAS SHA readbacks, no private credential or hypothetical repaired account.'})
