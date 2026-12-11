from common import *
import json
l=ledger();h=read_json(OUT/'history.json');prev=h['previous_completed_task'];print('previous keys',prev.keys())
records=[]
for d in prev['deliveries']:
    if d.get('economic_review_ref'):
        ref=d['economic_review_ref'];p=l.store.resolve(ref['sha256']);obj=read_json(p)
        records.append({'kind':'previous_review','ref':ref,'resolved':str(p),'keys':list(obj)})
        print(d['item_id'],json.dumps(obj.get('analysis',{}),ensure_ascii=False)[:2500])
sha='1d6c36e776791186b349baae12ea19f390e0da0221bdf3a420248208fb7965e3'
p=l.store.resolve(sha);body=read_json(p)
items=body.get('items',body.get('body',{}).get('items',[]));print('EMN51',[(x['item_id'],x.get('title'),x['formula']) for x in items])
records.append({'kind':'EMN51-contracts','sha256':sha,'resolved':str(p)})
for query in sorted(OUT.glob('search-*.json')):
    obj=read_json(query);print('SEARCH',query.name,'current',[(x['item_id'],x.get('mechanisms')) for x in obj.get('current',[])])
    for row in obj.get('legacy',{}).get('matches',[]):
        print('LEGACY',json.dumps(row,ensure_ascii=False)[:1500])
    print('coverage',obj.get('legacy',{}).get('external_scan'))
freeze(OUT/'history-originals-read.json',records)
