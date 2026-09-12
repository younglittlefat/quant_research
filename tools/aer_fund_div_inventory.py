"""Read frozen source134 inputs and inventory raw events without deduplication."""
from collections import Counter,defaultdict
from datetime import datetime
from pathlib import Path
import json,math
import pandas as pd
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json,write_json,file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger
from aer_fund_div_inventory_source import ROOT,PREP,OUT,TRIAL,CODE,MARKET_SHA
DATE_FIELDS=['ann_date','imp_anndate','base_date','record_date','ex_date','pay_date','earpay_date','net_ex_date','account_date']
CORE=['record_date','ex_date','pay_date','div_cash'];ECONOMIC=['ann_date','imp_anndate',*CORE,'div_proc']
def encoded(value):return json.dumps(value,ensure_ascii=False,sort_keys=True,separators=(',',':'))
def date(value):
    if value is None or value=='':return None
    if not isinstance(value,str):raise ValueError('date is not a string')
    return datetime.strptime(value,'%Y%m%d' if len(value)==8 else '%Y-%m-%d').date().isoformat()
def unique(values):return [json.loads(x) for x in sorted({encoded(v) for v in values})]
def comparable_date(value):
    try:return date(value)
    except ValueError:return None  # The row-check file keeps the explicit original error.

def analyze(root):
    plan=read_json(root/'plan.json');codes=plan['source_contract']['actual_codes'];sources=read_json(root/'raw-source-index.json')['sources'];scan=read_json(root/'source-scan.json');raw=[]
    for source in sources:
        if source['format']=='json':rows=read_json(root/source['file'])['rows']
        else:
            frame=pd.read_parquet(root/source['file']);rows=frame.astype(object).where(pd.notnull(frame),None).to_dict('records')
        assert len(rows)==source['rows']
        for i,row in enumerate(rows):
            assert row['ts_code']==source['code']
            raw.append({'row_id':source['id']+':'+str(i),'source_id':source['id'],'source_file':source['file'],'row_index':i,'actual44':row['ts_code'] in codes,'raw':row})
    write_json(root/'all-raw-rows.json',raw);active=[r for r in raw if r['actual44']];checks=[]
    for item in active:
        row=item['raw'];dates={};errors=[]
        for field in DATE_FIELDS:
            try:dates[field]=date(row.get(field))
            except ValueError as exc:dates[field]=None;errors.append({'field':field,'error':str(exc),'value':row.get(field)})
        missing=[f for f in ['ann_date','record_date','ex_date','pay_date','div_cash'] if row.get(f) in [None,'']]
        cash=row.get('div_cash');cash_ok=isinstance(cash,(int,float)) and not isinstance(cash,bool) and math.isfinite(cash) and cash>=0
        if not cash_ok:errors.append({'field':'div_cash','error':'not finite nonnegative numeric cash','value':cash})
        if all(dates.get(k) for k in ['record_date','ex_date','pay_date']) and not dates['record_date']<dates['ex_date']<=dates['pay_date']:errors.append({'field':'chronology','error':'record<ex<=pay fails'})
        for f in ['record_date','ex_date','pay_date']:
            if dates['ann_date'] and dates[f] and dates['ann_date']>dates[f]:errors.append({'field':'ann_date/'+f,'error':'announcement after event'})
        a,b=plan['window']['start'],plan['window']['end'];material=[dates.get(f) for f in ['ann_date','imp_anndate','record_date','ex_date','pay_date']]
        in_scope=any(d and a<=d<=b for d in material) or bool(dates.get('record_date') and dates.get('pay_date') and dates['record_date']<=a and dates['pay_date']>=a)
        def bucket(d):return 'missing' if d is None else 'before' if d<a else 'after' if d>b else 'within'
        checks.append({'row_id':item['row_id'],'code':row['ts_code'],'dates':dates,'missing_material_fields':missing,'errors':errors,'cash_zero':cash==0,
          'in_replay_scope':in_scope,'ann_bucket':bucket(dates['ann_date']),'ex_bucket':bucket(dates['ex_date'])})
    write_json(root/'row-checks.json',checks);groups=[]
    for axis in ['ann_date','ex_date']:
        grouped=defaultdict(list)
        for row in active:grouped[(row['raw']['ts_code'],row['raw'].get(axis))].append(row)
        for (code,value),rows in sorted(grouped.items(),key=lambda kv:(kv[0][0],str(kv[0][1]))):
            allfields=sorted(set().union(*(r['raw'].keys() for r in rows)));changes={f:unique([r['raw'].get(f) for r in rows]) for f in allfields}
            changes={f:v for f,v in changes.items() if len(v)>1};nonnull={f:unique([r['raw'].get(f) for r in rows if r['raw'].get(f) not in [None,'']]) for f in ECONOMIC}
            nonnull_conflicts={f:v for f,v in nonnull.items() if len(v)>1};missing_variation={f:changes[f] for f in ECONOMIC if f in changes and any(v in [None,''] for v in changes[f])}
            same_core=all(f not in changes and rows[0]['raw'].get(f) not in [None,''] for f in CORE)
            groups.append({'axis':axis,'code':code,'value':value,'key_missing':value in [None,''],'rows':[r['row_id'] for r in rows],'row_count':len(rows),
             'distinct_sources':len({r['source_id'] for r in rows}),'within_source_counts':dict(Counter(r['source_id'] for r in rows)),'differing_fields':changes,
             'non_null_economic_conflicts':nonnull_conflicts,'missing_vs_present_economic_fields':missing_variation,'cash_and_settlement_fields_agree_complete':same_core,
             'identity_adjudicated':False,'duplicate_cash_summed':False})
    write_json(root/'diagnostic-groups.json',groups)
    coverage=[]
    for code in codes:
        found=[s for s in sources if s['code']==code];rr=[r for r in active if r['raw']['ts_code']==code];cc=[x for x in checks if x['code']==code]
        coverage.append({'code':code,'sources':found,'source_status':'missing_endpoint_evidence' if not found else 'only_empty_response' if not rr else 'raw_rows_present',
         'rows':len(rr),'unique_exact_record_values':len({encoded(r['raw']) for r in rr}),'rows_in_replay_scope':sum(c['in_replay_scope'] for c in cc),
         'ann_date_buckets':dict(Counter(c['ann_bucket'] for c in cc)),'ex_date_buckets':dict(Counter(c['ex_bucket'] for c in cc)),
         'missing_material_rows':sum(bool(c['missing_material_fields']) for c in cc),'invalid_rows':sum(bool(c['errors']) for c in cc),'source_history_complete':False})
    write_json(root/'carrier-coverage.json',coverage)
    canonical=[]
    for prefix in ['base','actions']:
        name=f'market127/snapshot44/{prefix}_cash_events.json';payload=read_json(root/'inputs'/name)
        events=payload.get('events',payload.get('cash_events',[])) if isinstance(payload,dict) else payload
        for i,event in enumerate(events):
            if event['ts_code'] not in codes:continue
            matches=[r for r in active if r['raw']['ts_code']==event['ts_code'] and comparable_date(r['raw'].get('ex_date'))==date(event['ex_date'])]
            expected={'record_date':date(event['record_date']),'ex_date':date(event['ex_date']),'pay_date':date(event['pay_date']),'div_cash':event['cash_per_share']}
            equal=[r['row_id'] for r in matches if all((comparable_date(r['raw'].get(k)) if k!='div_cash' else r['raw'].get(k))==v for k,v in expected.items())]
            canonical.append({'prefix':prefix,'event_index':i,'event':event,'source_rows_same_code_ex':[r['row_id'] for r in matches],
              'matching_raw_economic_rows':equal,'source_mapping_status':'economic_values_supported' if equal else 'raw_values_unmatched','canonical_qualification_changed':False})
    write_json(root/'canonical-event-comparison.json',canonical)
    summary={'actual_codes':codes,'source_objects_scanned':len(scan['objects']),'source_JSON_objects':sum(x['format']=='json' for x in scan['objects']),'source_bytes_verified':sum(x['byte_size'] for x in scan['objects']),
      'root_endpoint_counts':dict(Counter(x.get('endpoint') or '(no root endpoint)' for x in scan['objects'])),'raw_endpoint_sources':len(sources),'raw_rows_all_codes':len(raw),'raw_rows_actual44':len(active),
      'raw_extra_codes':sorted({r['raw']['ts_code'] for r in raw if not r['actual44']}),'coverage_counts':dict(Counter(c['source_status'] for c in coverage)),
      'missing_endpoint_codes':[c['code'] for c in coverage if c['source_status']=='missing_endpoint_evidence'],'empty_response_codes':[c['code'] for c in coverage if c['source_status']=='only_empty_response'],
      'rows_in_replay_scope':sum(c['in_replay_scope'] for c in checks),'rows_missing_material':sum(bool(c['missing_material_fields']) for c in checks),'rows_invalid':sum(bool(c['errors']) for c in checks),
      'ann_date_buckets':dict(Counter(c['ann_bucket'] for c in checks)),'ex_date_buckets':dict(Counter(c['ex_bucket'] for c in checks)),
      'group_counts':{axis:{'all':sum(g['axis']==axis for g in groups),'multirow':sum(g['axis']==axis and g['row_count']>1 for g in groups),
         'nonnull_economic_conflicts':sum(g['axis']==axis and bool(g['non_null_economic_conflicts']) for g in groups),'missing_vs_present':sum(g['axis']==axis and bool(g['missing_vs_present_economic_fields']) for g in groups),
         'complete_consistent_core':sum(g['axis']==axis and g['cash_and_settlement_fields_agree_complete'] for g in groups)} for axis in ['ann_date','ex_date']},
      'canonical_counts':{prefix:{'events':sum(c['prefix']==prefix for c in canonical),'raw_values_unmatched':sum(c['prefix']==prefix and not c['matching_raw_economic_rows'] for c in canonical)} for prefix in ['base','actions']},
      'network_calls':0,'new_accounts':0,'raw_rows_changed':False,'source_ready_for_development':False,'candidate_designed':False,
      'grouping_policy':'Both keys are diagnostic only; multiple source acquisitions and source-local repeats remain distinct. Core agreement is neither deduplication nor original/version identity. All rows and failures remain visible.',
      'scope_policy':'All retrieved history inventoried. Replay-relevant rows have a material date within the Base interval or entitlement spanning its start; announcement/ex bins retained separately. No full announcement completeness or unseen no-event claim.'}
    write_json(root/'inventory-summary.json',summary);return summary

def main():
    s=CentralStore();l=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT);assert l.status()['state']['trials'][TRIAL]['status']=='running' and not (OUT/'source-scan.json').exists()
    plan=read_json(OUT/'plan.json');selection=plan['source_contract']['selection'];manifest=read_json(s.resolve(MARKET_SHA))['files']
    for p in CODE:assert file_hash(p)==plan['source_contract']['code_refs'][p.name]['sha256']
    sources=[];objects=[];jsonbytes=0
    for name,ref in selection.items():
        assert ref==manifest[name];p=s.resolve(ref['sha256']);assert p.stat().st_size==ref['byte_size'];fmt='json' if name.endswith('.json') else 'parquet';record={'name':name,**ref,'format':fmt};copy=name in ['market-validation.json','market127/market/ready/provider/receipt.json'] or (name.startswith('market127/snapshot44/') and '/proofs/' not in name) or fmt=='parquet'
        if fmt=='json':
            jsonbytes+=p.stat().st_size;assert p.stat().st_size<=plan['source_contract']['max_JSON_bytes'] and jsonbytes<=plan['source_contract']['max_total_JSON_bytes'];payload=read_json(p)
            record.update(root_type=type(payload).__name__,root_keys=list(payload)[:24] if isinstance(payload,dict) else [],endpoint=payload.get('endpoint') if isinstance(payload,dict) else None)
            if record['endpoint']=='fund_div':
                rows=payload['rows'];params=payload['params'];assert isinstance(rows,list) and params.get('ts_code');copy=True
                sources.append({'id':f'source-{len(sources):03}','code':params['ts_code'],'format':fmt,'file':'inputs/'+name,'sha256':ref['sha256'],'rows':len(rows),
                  'parameters':params,'retrieved_at':payload.get('retrieved_at'),'fields':payload.get('fields'),'identity':'archived per-code provider response; completeness not asserted'})
        if copy:
            dest=OUT/'inputs'/name;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes(p.read_bytes());assert file_hash(dest)==ref['sha256'];record['copied_file']=dest.relative_to(OUT).as_posix()
        objects.append(record)
    receipt=read_json(OUT/'inputs/market127/market/ready/provider/receipt.json');config=read_json(OUT/'inputs/market-validation.json')['actual_relocated_config']
    for name,code in [('market127/market/ready/provider/03-fund_div.parquet','510300.SH'),('market127/source107/provider/02-fund_div.parquet','159930.SZ')]:
        frame=pd.read_parquet(OUT/'inputs'/name);hash_=selection[name]['sha256'];permissions=[r for r in config['permission_receipts'] if r['endpoint']=='fund_div' and r['evidence_ref']['sha256']==hash_];assert len(permissions)==1 and permissions[0]['status']=='verified' and permissions[0]['points']<=8000
        if code=='510300.SH':
            req=[r for r in receipt['requests'] if r['endpoint']=='fund_div'];assert len(req)==1 and req[0]['sha256']==hash_ and req[0]['parameters']['ts_code']==code and req[0]['rows']==len(frame);parameters=req[0]['parameters']
        else:assert frame.empty and permissions[0]['source_response_status']=='empty_response';parameters={'ts_code':code,'binding':'existing131 permission and snapshot energy source proof'}
        sources.append({'id':f'source-{len(sources):03}','code':code,'format':'parquet','file':'inputs/'+name,'sha256':hash_,'rows':len(frame),'parameters':parameters,
          'retrieved_at':None,'fields':list(frame.columns),'identity':'archived provider receipt; original retrieval clock not present in this parquet','permission':permissions[0]})
    write_json(OUT/'source-scan.json',{'objects':objects,'source_bundle_sha256':MARKET_SHA,'verified_JSON_bytes':jsonbytes,'no_source_network_calls':True});write_json(OUT/'raw-source-index.json',{'sources':sources})
    result=analyze(OUT);print(json.dumps(result,ensure_ascii=False),flush=True)
if __name__=='__main__':main()
