"""Source138: retained raw dividend observations and actual Base-day input coverage."""
from collections import defaultdict
from pathlib import Path
import json
import numpy as np
import pandas as pd
from quant_research.adapters.storage import read_json,write_json,file_hash

FIELDS=['ann_date','imp_anndate','div_proc','record_date','ex_date','pay_date','div_cash']
DATES=['ann_date','imp_anndate','record_date','ex_date','pay_date']
SUPPORT={('512400.SH','20240911'):{'kind':'complete_current_primary_original','record_date':'20240913','ex_date':'20240918','pay_date':'20240923','div_cash':.01},
 ('159919.SZ','20210828'):{'kind':'primary_ex_date_and_complete_secondary_copy','record_date':'20210910','ex_date':'20210913','pay_date':'20210914','div_cash':.07}}

def clean(v):
    if isinstance(v,dict):return {k:clean(x) for k,x in v.items()}
    if isinstance(v,list):return [clean(x) for x in v]
    return None if isinstance(v,float) and not np.isfinite(v) else v

def date(v):
    if v in [None,'']:return None
    text=str(v).replace('-','')
    assert len(text)==8 and text.isdigit(),repr(v)
    return pd.Timestamp(text).strftime('%Y-%m-%d')

def analyze(root):
    root=Path(root);pf=read_json(root/'provenance/preflight.json');plan=read_json(root/'plan.json')
    target=pd.read_parquet(root/'inputs/source131/targets.parquet');dates=target['formation_date'].astype(str).tolist();codes=plan['source_contract']['actual_codes']
    assert len(dates)==1222 and dates==pf['formation_dates'] and set(target.columns)==set(codes+['formation_date']) and len(codes)==44
    assert file_hash(root/'inputs/source131/targets.parquet')==pf['target_ref']['sha256']
    observations={};responses=[]
    def add_response(path,sha,code,rows,clock,clock_role,origin):
        assert file_hash(path)==sha and (code in codes or not rows)
        responses.append({'sha256':sha,'code':code,'rows':len(rows),'clock':clock,'clock_role':clock_role,'origin':origin})
        for i,raw in enumerate(rows):
            raw=clean(raw);assert raw['ts_code']==code
            identity=f'{sha}:{code}:{i}'
            item={'id':identity,'sha256':sha,'row_index':i,'code':code,'raw':raw,'clock':clock,'clock_role':clock_role}
            if identity in observations:assert observations[identity]==item
            else:observations[identity]=item
    sources=read_json(root/'inputs/source134/raw-source-index.json')['sources']
    for src in sources:
        p=root/'inputs/source134'/src['file']
        rows=read_json(p)['rows'] if src['format']=='json' else pd.read_parquet(p).to_dict('records')
        assert len(rows)==src['rows'];add_response(p,src['sha256'],src['code'],rows,src['retrieved_at'],'retrieved_at','source134')
    index=read_json(root/'inputs/source135/recovery-index.json')
    for obj in index['objects']:
        if obj['origin']['phase']=='contracts':continue
        p=root/'inputs/source135'/obj['file']
        assert p.exists() # Selection excludes only the four current backfill control documents.
        body=read_json(p)
        if 'rows_by_code' in body:
            for code,rows in body['rows_by_code'].items():add_response(p,obj['sha256'],code,rows,body['queried_at'],'queried_at','source135_DB')
        else:
            assert body['status']=='completed';add_response(p,obj['sha256'],body['params']['ts_code'],body['rows'],body['fetched_at'],'fetched_at','source135_provider')
    rows=list(observations.values());assert all(r['code'] in codes for r in rows)
    embedded=read_json(root/'inputs/source134/embedded-supplement-v2/embedded-rows.json');pointer_checks=[]
    for r in embedded:
        ptr=r['original_pointer'];key=f"{ptr['sha256']}:{r['code']}:{ptr['row_index']}"
        original=observations[key];assert original['raw']==r['row']
        pointer_checks.append({'observation':key,'fields':len(r['row']),'clock_role':original['clock_role']})
    grouped=defaultdict(list)
    for r in rows:grouped[(r['code'],r['raw'].get('ann_date') or r['id'])].append(r)
    groups=[]
    for (code,ann),items in sorted(grouped.items()):
        vals={k:sorted({json.dumps(r['raw'].get(k),ensure_ascii=False,sort_keys=True) for r in items if r['raw'].get(k) is not None}) for k in FIELDS}
        vals={k:[json.loads(x) for x in value] for k,value in vals.items()}
        missing=[k for k in FIELDS if any(r['raw'].get(k) is None for r in items)];conflicts=[k for k in FIELDS if len(vals[k])>1]
        clocks=[date(v) for k in DATES for v in vals[k]];clocks=[d for d in clocks if d]
        announcements=[date(v) for v in vals['ann_date']];pay=[date(v) for v in vals['pay_date']]
        first=min(announcements) if announcements else dates[0];last=max(pay) if pay else dates[-1]
        in_scope=any(dates[0]<=d<=dates[-1] for d in clocks) or first<=dates[0]<=last
        chronological=[]
        for r in items:
            a,b,c=[date(r['raw'].get(k)) for k in ['record_date','ex_date','pay_date']]
            chronological.append('missing' if not all([a,b,c]) else 'record_equals_ex_convention_unproven' if a==b<=c else 'strict_native_order' if a<b<=c else 'other_order_conflict')
        support=SUPPORT.get((code,ann));checks=[]
        if support:
            for field in ['record_date','ex_date','pay_date','div_cash']:
                checks.append({'field':field,'document_value':support[field],'observed_values':vals[field],'all_agree':all(v==support[field] for v in vals[field]) and bool(vals[field])})
        groups.append({'id':f'{code}:{ann}','code':code,'ann_date':ann if announcements else None,'row_ids':[r['id'] for r in items],
         'values':vals,'missing_fields':missing,'conflicting_fields':conflicts,'chronology_observations':dict(__import__('collections').Counter(chronological)),
         'material_to_window':in_scope,'conditional_available_at':(pd.Timestamp(first)+pd.Timedelta(days=1)).isoformat()+'+08:00' if announcements else None,
         'active_start':first,'active_end':last,'current_original_support':support,'document_comparisons':checks,
         'event_completeness_certified':False,'immutable_first_vintage_certified':False,'investor_credit_time_certified':False})
    comparisons=[]
    for prefix in ['base','actions']:
        body=read_json(root/f'inputs/source134/inputs/market127/snapshot44/{prefix}_cash_events.json');events=body if isinstance(body,list) else body.get('events',body.get('cash_events'))
        for i,event in enumerate(events):
            matched=[r['id'] for r in rows if r['code']==event['ts_code'] and all(date(r['raw'].get(k))==event[k] for k in ['record_date','ex_date','pay_date']) and float(r['raw'].get('div_cash') or 0)==event['cash_per_share']]
            comparisons.append({'prefix':prefix,'event_index':i,'event':event,'matching_raw_economic_rows':matched,'canonical_qualification_changed':False})
    assert len(comparisons)==97 and all(r['matching_raw_economic_rows'] for r in comparisons)
    bycode={code:[g for g in groups if g['code']==code] for code in codes};cutoff=pd.DatetimeIndex(dates)+pd.Timedelta(hours=23,minutes=59);daily=[];vector_checks=[]
    for code in codes:
        gs=bycode[code];code_sources=[r for r in responses if r['code']==code];assert code_sources
        for day in dates:
            known=[g for g in gs if g['ann_date'] and date(g['ann_date'])<day]
            active=[g for g in known if g['active_start']<=day<=g['active_end']]
            current=sum(pd.Timestamp(r['clock']).tz_convert('Asia/Shanghai').tz_localize(None)<=pd.Timestamp(day)+pd.Timedelta(hours=23,minutes=59) for r in code_sources if r['clock'])
            daily.append({'code':code,'formation_date':day,'known_groups':len(known),'active_groups':len(active),
             **{k+'_groups':sum(day in [date(v) for v in g['values'][k]] for g in known) for k in ['record_date','ex_date','pay_date']},
             'conflicting_active_groups':sum(bool(g['conflicting_fields']) for g in active),'missing_active_groups':sum(bool(g['missing_fields']) for g in active),
             'full_primary_supported_active_groups':sum(bool(g['current_original_support']) and g['current_original_support']['kind']=='complete_current_primary_original' for g in active),
             'responses_observed_by_cutoff':int(current),'responses_with_unknown_clock':sum(not r['clock'] for r in code_sources),'scope_status':'observed_active_events_completeness_unproven' if active else 'no_observed_active_event_completeness_unproven',
             'source_ready_for_development':False})
        vector=np.zeros((len(dates),8),dtype=int)
        for g in gs:
            known=(cutoff>=pd.Timestamp(g['conditional_available_at']).tz_localize(None)) if g['conditional_available_at'] else np.zeros(len(dates),dtype=bool)
            active=known & (pd.DatetimeIndex(dates)>=pd.Timestamp(g['active_start'])) & (pd.DatetimeIndex(dates)<=pd.Timestamp(g['active_end']))
            vector[:,0]+=known;vector[:,1]+=active
            for i,k in enumerate(['record_date','ex_date','pay_date'],2):vector[:,i]+=known & pd.DatetimeIndex(dates).isin([date(v) for v in g['values'][k]])
            vector[:,5]+=active*bool(g['conflicting_fields']);vector[:,6]+=active*bool(g['missing_fields'])
            vector[:,7]+=active*(bool(g['current_original_support']) and g['current_original_support']['kind']=='complete_current_primary_original')
        keys=['known_groups','active_groups','record_date_groups','ex_date_groups','pay_date_groups','conflicting_active_groups','missing_active_groups','full_primary_supported_active_groups']
        observed=np.array([[r[k] for k in keys] for r in daily[-len(dates):]],dtype=int);assert np.array_equal(vector,observed)
        vector_checks.append({'code':code,'cells':int(vector.size),'equal':True})
    frame=pd.DataFrame(daily);assert len(frame)==53768 and not frame[['code','formation_date']].duplicated().any()
    frame.to_parquet(root/'daily-input.parquet',index=False)
    material=[g for g in groups if g['material_to_window']]
    metrics={'carriers':len(codes),'formation_dates':len(dates),'daily_cells':len(frame),'physical_response_code_records':len(responses),'unique_raw_observations':len(rows),'diagnostic_groups':len(groups),
     'material_groups':len(material),'groups_with_conflicts':sum(bool(g['conflicting_fields']) for g in groups),'material_groups_with_conflicts':sum(bool(g['conflicting_fields']) for g in material),
     'material_groups_with_missing_fields':sum(bool(g['missing_fields']) for g in material),'material_groups_with_full_primary_original':sum(bool(g['current_original_support']) and g['current_original_support']['kind']=='complete_current_primary_original' for g in material),
     'active_cells':int(frame['active_groups'].gt(0).sum()),'conflicting_active_cells':int(frame['conflicting_active_groups'].gt(0).sum()),'missing_active_cells':int(frame['missing_active_groups'].gt(0).sum()),
     'current_response_available_cells':int(frame['responses_observed_by_cutoff'].gt(0).sum()),'no_observed_active_cells':int(frame['active_groups'].eq(0).sum()),
     'responses_with_unknown_clock':sum(not r['clock'] for r in responses),'canonical_events_supported':len(comparisons),'embedded_rows_verified':len(pointer_checks),'embedded_fields_verified':sum(r['fields'] for r in pointer_checks),'independent_daily_value_checks':sum(r['cells'] for r in vector_checks),
     'source_ready_for_development':False,'new_accounts':0,'network_calls':0}
    write_json(root/'raw-observations.json',{'rows':rows,'responses':responses,'embedded_pointer_checks':pointer_checks})
    write_json(root/'diagnostic-event-groups.json',{'groups':groups,'group_identity_adjudicated':False})
    write_json(root/'canonical-comparison.json',{'events':comparisons,'raw_or_canonical_rows_changed':False})
    write_json(root/'material-source-gaps.json',{'groups':material,'all44_no_event_history_unproven':True,'policy':'Groups are observed lookup targets, not a complete real-event census; never sum duplicate cash.'})
    write_json(root/'daily-verification.json',{'metrics':metrics,'vector_checks':vector_checks,'scope':plan['source_contract'],'candidate_designed':False})
    return metrics

if __name__=='__main__':
    import sys
    print(json.dumps(analyze(Path(sys.argv[1])),ensure_ascii=False))
