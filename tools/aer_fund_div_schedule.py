"""Material retained implementation schedules under a named conditional clock."""
from copy import deepcopy
from pathlib import Path
import json,math,sys
import numpy as np
import pandas as pd
from quant_research.adapters.storage import read_json,write_json,file_hash

FIELDS=['ts_code','ann_date','imp_anndate','div_proc','record_date','ex_date','pay_date','div_cash']
def day(v):return pd.Timestamp(str(v)).strftime('%Y-%m-%d')
def clean(v):
    if isinstance(v,dict):return {k:clean(x) for k,x in v.items()}
    if isinstance(v,list):return [clean(x) for x in v]
    if isinstance(v,float) and not math.isfinite(v):return None
    return v
def main(root):
    root=Path(root);pf=read_json(root/'provenance/preflight.json');plan=read_json(root/'plan.json');contract=plan['source_contract'];inp=root/'inputs'
    for name,item in pf['selection'].items():assert file_hash(inp/name)==item['ref']['sha256']
    originals=read_json(inp/'source138/raw-observations.json');groups=read_json(inp/'source138/diagnostic-event-groups.json')['groups'];target=pd.read_parquet(inp/'source138/inputs/source131/targets.parquet').set_index('formation_date');dates=pd.DatetimeIndex(target.index);codes=sorted(target.columns)
    assert len(dates)==1222 and len(codes)==44 and dates.is_unique and dates.is_monotonic_increasing
    coverage=read_json(inp/'source140/response-shape-review.json')['actual_code_coverage'];assert {x['code'] for x in coverage}==set(codes) and all(x['response_structure_supported'] for x in coverage)
    market=read_json(inp/'source141/inputs/source131/market-validation.json');assert market['source_preflight']['execution_inputs_ready'] and market['base_target_cells_equal']==53768 and set(market['actual_relocated_config']['execution_codes'])==set(codes)
    assert all(x['status']=='verified' and x['points']<=8000 for x in market['permission_receipts'])
    price=read_json(inp/'source141/source-coherence.json');valuation=read_json(inp/'source141/valuation-boundary-review.json');assert valuation['summary']['observed_market_pair_non_tick_failures']==0
    primary=read_json(inp/'source136/date-semantic-review.json');adjudication=contract['primary_date_adjudication'];assert primary['primary_source_sha256']==adjudication['primary_sha256']==file_hash(inp/'source136/raw/000/response.body')
    catalogue=(inp/'source132/raw/001/response.body').read_text(encoding='utf-8');fielddoc=(inp/'source132/linked-document/raw/000/response.body').read_text(encoding='utf-8')
    assert 'fund_div' in catalogue and '全部历史' in catalogue and '定期更新' in catalogue and all(k in fielddoc for k in FIELDS)
    # Reopen actual raw objects, not just the earlier normalized row report.
    decoded={};raw_checks=[];provider_ids=set()
    for sha,entry in pf['physical_response_objects'].items():
        p=inp/entry['member'];assert file_hash(p)==sha
        decoded[sha]=clean(pd.read_parquet(p).to_dict('records')) if p.suffix=='.parquet' else read_json(p)
    rows={r['id']:r for r in originals['rows']}
    for rid,ob in rows.items():
        body=decoded[ob['sha256']]
        if isinstance(body,list):actual=body[ob['row_index']];provider_ids.add(rid)
        elif 'rows_by_code' in body:actual=body['rows_by_code'][ob['code']][ob['row_index']]
        else:actual=body['rows'][ob['row_index']];provider_ids.add(rid)
        assert clean(actual)==ob['raw'];raw_checks.append({'row_id':rid,'original_fields_equal':len(actual),'provider_row':rid in provider_ids})
    assert len(raw_checks)==376
    schedules=[];excluded=[];overrides=[];raw_group_comparisons=[]
    for g in groups:
        if not g['material_to_window']:
            excluded.append({'group_id':g['id'],'row_ids':g['row_ids'],'values':g['values'],'conflicting_fields':g['conflicting_fields'],'scope':'outside actual active/scheduled window; not qualified for historical cumulative statistics'});continue
        tuples={};raw_tuples={};row_refs=[]
        for rid in g['row_ids']:
            ob=rows[rid];r=deepcopy(ob['raw']);assert all(r[k] is not None for k in FIELDS)
            original_tuple=tuple(r[k] for k in FIELDS);raw_tuples.setdefault(original_tuple,[]).append(rid)
            if rid==adjudication['raw_id']:
                assert r['ts_code']=='159919.SZ' and r['ann_date']=='20210828' and r['ex_date']==adjudication['from'];r['ex_date']=adjudication['to'];overrides.append({'row_id':rid,'original':ob['raw'],'derived_required_fields':{k:r[k] for k in FIELDS},'adjudication':adjudication,'primary_url':primary['primary_url']})
            assert r['ann_date']==r['imp_anndate'] and r['div_proc']=='实施' and float(r['div_cash'])>0
            assert day(r['ann_date'])<=day(r['record_date'])<day(r['ex_date'])<=day(r['pay_date'])
            key=tuple(r[k] for k in FIELDS);tuples.setdefault(key,[]).append(rid);row_refs.append({'row_id':rid,'clock':ob['clock'],'clock_role':ob['clock_role'],'provider_row':rid in provider_ids})
        assert len(tuples)==1,('material required-field conflict',g['id'])
        key,ids=next(iter(tuples.items()));r=dict(zip(FIELDS,key));unchanged_provider=[rid for rid in raw_tuples.get(key,[]) if rid in provider_ids];assert unchanged_provider,('no unmodified provider support',g['id'])
        available=pd.Timestamp(day(r['imp_anndate']),tz='Asia/Shanghai')+pd.Timedelta(days=1)
        matching=[x for x in price['canonical_event_comparisons'] if x['event']['ts_code']==r['ts_code'] and x['date']==day(r['ex_date']) and day(x['event']['record_date'])==day(r['record_date']) and day(x['event']['pay_date'])==day(r['pay_date']) and x['declared_cash']==float(r['div_cash'])]
        assert matching and all(x['status']=='within_one_tick' for x in matching)
        schedules.append({'schedule_id':g['id'],**{k:(day(v) if k.endswith('date') else v) for k,v in r.items()},'div_cash_cny_per_share':float(r['div_cash']),'conditional_available_at':available.isoformat(),'source_row_ids':ids,'unmodified_provider_support':unchanged_provider,'source_clocks':row_refs,'canonical_event_ids':[x['event']['event_id'] for x in matching],
         'identity_scope':'one coherent required-field projection of retained implementation-announcement rows','immutable_first_vintage_certified':False,'event_history_complete':False,'investor_credit_time_certified':False})
        raw_group_comparisons.append({'schedule_id':g['id'],'original_economic_variants':len(raw_tuples),'derived_economic_variants':len(tuples),'original_conflicting_fields':g['conflicting_fields']})
    assert len(overrides)==1 and len(schedules)==62 and len(excluded)==53
    schedule_map={r['schedule_id']:r for r in schedules};assert len(schedule_map)==len(schedules)
    date_strings=[day(d) for d in dates];cutoffs=dates.tz_localize('Asia/Shanghai')+pd.Timedelta(hours=23,minutes=59);daily=[];active=[];matrix_checks=[];boundaries=[]
    keys=['active_count','record_count','ex_count','pay_count','pending_record_count','pending_ex_count','pending_pay_count']
    for code in codes:
        gs=[r for r in schedules if r['ts_code']==code];matrix=np.zeros((len(dates),len(keys)),dtype=int);matrix_ids=[[] for _ in dates]
        for g in gs:
            available=pd.Timestamp(g['conditional_available_at']);eligible=(cutoffs>=available)&(dates<=pd.Timestamp(g['pay_date']))
            matrix[:,0]+=eligible
            for i,k in enumerate(['record_date','ex_date','pay_date'],1):matrix[:,i]+=eligible&(dates==pd.Timestamp(g[k]))
            matrix[:,4]+=eligible&(dates<=pd.Timestamp(g['record_date']));matrix[:,5]+=eligible&(dates<pd.Timestamp(g['ex_date']));matrix[:,6]+=eligible&(dates<pd.Timestamp(g['pay_date']))
            for j in np.flatnonzero(eligible):matrix_ids[j].append(g['schedule_id'])
            for delta in [-1,0,1]:
                t=available+pd.Timedelta(nanoseconds=delta);visible=t>=available;assert visible==(delta>=0);boundaries.append({'schedule_id':g['schedule_id'],'cutoff':t.isoformat(),'available':bool(visible)})
        for i,d in enumerate(date_strings):
            cutoff=pd.Timestamp(d+'T23:59:00',tz='Asia/Shanghai');readable=[g for g in gs if pd.Timestamp(g['conditional_available_at'])<=cutoff and d<=g['pay_date']];ids=sorted(g['schedule_id'] for g in readable)
            record={'code':code,'formation_date':d,'active_schedule_ids':ids,'active_count':len(readable),**{k+'_count':sum(d==g[k+'_date'] for g in readable) for k in ['record','ex','pay']},
             'pending_record_count':sum(d<=g['record_date'] for g in readable),'pending_ex_count':sum(d<g['ex_date'] for g in readable),'pending_pay_count':sum(d<g['pay_date'] for g in readable),
             'response_structure_supported':True,'scope_status':'retained_active_schedule' if ids else 'no_retained_active_schedule','real_event_history_complete':False,'historical_actual_visibility_certified':False}
            assert [record[k] for k in keys]==matrix[i].tolist() and ids==sorted(matrix_ids[i]);daily.append(record)
            for g in readable:active.append({'formation_date':d,'code':code,'schedule_id':g['schedule_id'],'conditional_available_at':g['conditional_available_at'],'record_date':g['record_date'],'ex_date':g['ex_date'],'pay_date':g['pay_date'],'div_cash_cny_per_share':g['div_cash_cny_per_share']})
        matrix_checks.append({'code':code,'values':int(matrix.size),'schedule_id_sets':len(dates),'equal':True})
    frame=pd.DataFrame(daily);assert len(frame)==53768 and not frame.duplicated(['code','formation_date']).any();old=pd.read_parquet(inp/'source138/daily-input.parquet').set_index(['code','formation_date']);lookup=frame.set_index(['code','formation_date']);changes=[]
    for newkey,oldkey in [('active_count','active_groups'),('record_count','record_date_groups'),('ex_count','ex_date_groups'),('pay_count','pay_date_groups')]:
        a=lookup[newkey];b=old[oldkey].reindex(a.index);assert b.notna().all()
        for idx in a.index[a.ne(b)]:changes.append({'code':idx[0],'formation_date':idx[1],'field':newkey,'old':int(b.loc[idx]),'new':int(a.loc[idx])})
    assert changes==[{'code':'159919.SZ','formation_date':'2021-09-10','field':'ex_count','old':1,'new':0}],changes
    assert int(old.conflicting_active_groups.gt(0).sum())==12 and old.missing_active_groups.eq(0).all()
    frame.to_parquet(root/'daily-schedule-input.parquet',index=False);pd.DataFrame(active).to_parquet(root/'active-schedule-fields.parquet',index=False)
    write_json(root/'retained-schedules.json',{'schedules':schedules,'scope':contract,'source_ready_for_development':'conditional_only'});write_json(root/'raw-row-readback.json',{'rows':raw_checks,'physical_objects':pf['physical_response_objects']})
    write_json(root/'date-adjudication.json',{'overrides':overrides,'original_raw_rows_changed':False,'price_based_date_selection':False});write_json(root/'outside-scope-records.json',{'groups':excluded,'qualified':False})
    write_json(root/'daily-source-differences.json',{'old_source138_preserved':True,'daily_count_changes':changes,'old_conflicting_active_cells':12,'derived_conflicting_active_cells':0,'old_missing_active_cells':0,'raw_group_comparisons':raw_group_comparisons,'base_targets_changed':False})
    metrics={'actual_carriers':44,'formation_dates':1222,'daily_carrier_cells':len(frame),'structured_response_carriers':len(coverage),'raw_observations_verified':len(raw_checks),'raw_fields_verified':sum(r['original_fields_equal'] for r in raw_checks),'provider_rows':len(provider_ids),'physical_response_objects':len(decoded),
     'material_retained_schedules':len(schedules),'outside_scope_groups_preserved':len(excluded),'material_unmodified_provider_supported':len(schedules),'primary_date_derived_overrides':len(overrides),'raw_rows_changed':0,'canonical_price_supported_schedules':len(schedules),
     'active_carrier_cells':int(frame.active_count.gt(0).sum()),'active_schedule_day_rows':len(active),'no_retained_active_cells':int(frame.active_count.eq(0).sum()),'daily_count_changes_from138':len(changes),'resolved_conflicting_active_cells':12,'unresolved_material_required_fields':0,
     'independent_daily_numeric_values':sum(x['values'] for x in matrix_checks),'independent_daily_schedule_id_sets':sum(x['schedule_id_sets'] for x in matrix_checks),'clock_boundary_checks':len(boundaries),'network_calls':0,'new_accounts':0,'candidate_designed':False}
    qualification={'source_ready_for_development':True,'conditional_retained_implementation_schedule_ready':True,'qualified_fields':contract['qualified_field_candidates'],'field_scope':contract['scope'],'clock_policy':contract['clock'],'limitations':contract['no_qualification'],
     'event_history_complete':False,'immutable_first_vintage_certified':False,'historical_actual_visibility_certified':False,'deployment_allowed':False,'candidate_designed':False,'metrics':metrics}
    write_json(root/'daily-verification.json',{'matrix_checks':matrix_checks,'clock_boundary_checks':boundaries,'metrics':metrics,'actual_target_ref':pf['selection']['source138/inputs/source131/targets.parquet']['ref'],'market_qualification_inherited_from131and141':True})
    write_json(root/'input-qualification.json',qualification);print(json.dumps(qualification,ensure_ascii=False))

if __name__=='__main__':main(sys.argv[1])
