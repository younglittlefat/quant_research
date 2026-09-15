"""Offline exact-source comparisons; prices never supply action amounts or ratios."""
from collections import Counter,defaultdict
from decimal import Decimal
from pathlib import Path
import json,math,sys
import numpy as np
import pandas as pd
from quant_research.adapters.storage import read_json,write_json,file_hash

def day(x):return pd.Timestamp(str(x)).strftime('%Y-%m-%d')
def count(rows):return dict(sorted(Counter(r['status'] for r in rows).items()))

def main(root):
    root=Path(root);pf=read_json(root/'provenance/preflight.json');inp=root/'inputs'
    for n,item in pf['selection'].items():assert file_hash(inp/n)==item['ref']['sha256']
    source=inp/'source131';snap=source/'market127/snapshot44';market=read_json(source/'market-validation.json');config=market['actual_relocated_config'];codes=config['execution_codes']
    target_path=next((inp/n for n in pf['selection'] if n.endswith('frozen_targets.parquet')));targets=pd.read_parquet(target_path).set_index('formation_date');dates=pd.DatetimeIndex(targets.index);targets.index=dates
    assert len(codes)==44 and len(dates)==1222 and set(targets)==set(codes) and dates.is_unique and dates.is_monotonic_increasing
    calendar=read_json(source/'market127/market/provider_sources/calendar_ref.json')['rows'];calendar=pd.DatetimeIndex(sorted({pd.Timestamp(r['cal_date']) for r in calendar if r['is_open'] and dates[0]<=pd.Timestamp(r['cal_date'])<=dates[-1]}));assert calendar.equals(dates)
    assert market['base_target_cells_equal']==53768 and market['source_preflight']['execution_inputs_ready']
    manifest=read_json(snap/'manifest.json')['entries'];base=pd.read_parquet(snap/'base_quotes.parquet');other=pd.read_parquet(snap/'etf_quotes.parquet')
    for name in ['base_quotes','etf_quotes','base_cash_events','actions_cash_events','base_share_actions','actions_share_actions']:assert file_hash(snap/manifest[name]['file'])==manifest[name]['sha256']
    base.trade_date=pd.to_datetime(base.trade_date);other.trade_date=pd.to_datetime(other.trade_date);base_codes=set(base.ts_code)
    extra=other[~other.ts_code.isin(base_codes)][['trade_date','ts_code','raw_open','raw_close','raw_pre_close','raw_volume']].rename(columns={f'raw_{n}':n for n in ['open','close','pre_close','volume']})
    raw=pd.concat([base,extra],ignore_index=True);assert not raw.duplicated(['trade_date','ts_code']).any()
    frames={n:raw.pivot(index='trade_date',columns='ts_code',values=n).reindex(index=dates,columns=codes) for n in ['open','close','pre_close','volume']}
    for n,f in frames.items():assert np.isfinite(f.to_numpy()).all() and ((f>=0).all().all() if n=='volume' else (f>0).all().all())
    # Independent source lookup proves the actual Base-first precedence for every cell.
    blookup=base.set_index(['trade_date','ts_code']);elookup=other.set_index(['trade_date','ts_code']);cell_checks=0;overlap=[]
    for c in codes:
        for dt in dates:
            source_row=(blookup if c in base_codes else elookup).loc[(dt,c)]
            for n,f in frames.items():
                actual=float(source_row[n if c in base_codes else 'raw_'+n]);assert actual==float(f.at[dt,c]);cell_checks+=1
                if c in base_codes and (dt,c) in elookup.index:
                    alternative=float(elookup.loc[(dt,c),'raw_'+n])
                    if actual!=alternative:overlap.append({'code':c,'date':day(dt),'field':n,'actual_base':actual,'other_raw':alternative})
    all_cash=[];all_splits=[]
    for prefix,allowed in [('base',set(codes)&base_codes),('actions',set(codes)-base_codes)]:
        for e in read_json(snap/f'{prefix}_cash_events.json'):
            if e['ts_code'] in allowed and pd.Timestamp(e['record_date']) in dates:all_cash.append({**e,'source_scope':prefix})
        for e in read_json(snap/f'{prefix}_share_actions.json'):
            if e['ts_code'] in allowed and pd.Timestamp(e['record_date']) in dates and pd.Timestamp(e['effective_date']) in dates:all_splits.append({**e,'source_scope':prefix})
    cash_map=defaultdict(list);split_map=defaultdict(list);basis=read_json(snap/'post_split_dividend_basis.json')
    for e in all_cash:cash_map[(e['ts_code'],day(e['ex_date']))].append(e)
    for e in all_splits:split_map[(e['ts_code'],day(e['effective_date']))].append(e)
    string_dates=[day(d) for d in dates];prior=dict(zip(string_dates[1:],string_dates[:-1]));lookup=raw.set_index(['ts_code','trade_date']);numeric_checks=[]

    def assess(c,d,cash,record=None):
        d=day(d);r={'code':c,'date':d,'declared_cash':cash,'previous_session':prior.get(d)}
        if d not in string_dates:r['status']='outside_actual_window';return r
        if d not in prior:r['status']='first_window_day_without_predecessor';return r
        dt=pd.Timestamp(d);pdt=pd.Timestamp(prior[d]);pc=float(frames['close'].at[pdt,c]);pre=float(frames['pre_close'].at[dt,c]);declared=split_map.get((c,d),[])
        r.update(previous_close=pc,pre_close=pre,volume=float(frames['volume'].at[dt,c]),previous_volume=float(frames['volume'].at[pdt,c]),declared_share_events=[e['event_id'] for e in declared])
        if len(declared)>1:r['status']='multiple_declared_share_events_not_aggregated';return r
        ratio=float(declared[0]['ratio']) if declared else 1.;assert math.isfinite(ratio) and ratio>0
        direct=pc-pre-cash;adjusted=pc/ratio-pre-cash
        exact=float(Decimal(str(pc))/Decimal(str(ratio))-Decimal(str(pre))-Decimal(str(cash)));assert abs(adjusted-exact)<1e-9;numeric_checks.append(abs(adjusted-exact))
        r.update(declared_ratio=ratio,direct_cash_residual=direct,declared_split_cash_residual=adjusted)
        supports=[{'basis_key':k,**v} for k,v in basis.items() if v['ts_code']==c and day(v['effective_date'])==d and float(v['ratio'])==ratio and (record is None or day(v['record_date'])==day(record))]
        if declared and cash and not supports:r['status']='concurrent_cash_share_basis_unresolved';return r
        if supports:r['concurrent_basis']=supports
        r['status']='within_one_tick' if abs(adjusted)<=.001+1e-9 else 'unexplained_non_tick_residual'
        return r

    # The original account-input view uses exactly its saved cash declarations.
    daily=[]
    for c in codes:
        for d in string_dates:
            events=cash_map.get((c,d),[]);amounts={float(e['cash_per_share']) for e in events}
            if len(amounts)>1:r={'code':c,'date':d,'status':'multiple_cash_amounts_not_aggregated'}
            else:r=assess(c,d,next(iter(amounts),0.),events[0]['record_date'] if events else None)
            r['cash_event_ids']=[e['event_id'] for e in events];daily.append(r)
    pd.DataFrame([{k:v for k,v in r.items() if k not in ['concurrent_basis','cash_event_ids','declared_share_events']} for r in daily]).to_parquet(root/'daily-price-comparisons.parquet',index=False)
    canonical=[]
    for e in all_cash:canonical.append({'event':e,**assess(e['ts_code'],e['ex_date'],float(e['cash_per_share']),e['record_date'])})
    oldrows=read_json(inp/'source138/raw-observations.json')['rows'];observations={r['id']:r for r in oldrows};groups=read_json(inp/'source138/diagnostic-event-groups.json')['groups'];variants=[];primary=[]
    for g in groups:
        if not g['material_to_window']:continue
        seen={}
        for rid in g['row_ids']:
            ob=observations[rid];r=ob['raw'];assert ob['code']==g['code']
            key=(day(r['ex_date']),float(r['div_cash']),day(r['record_date']),day(r['pay_date']))
            seen.setdefault(key,[]).append(rid)
        for (ex,cash,record,pay),ids in seen.items():
            a=assess(g['code'],ex,cash,record);a.update(group_id=g['id'],row_ids=ids,record_date=record,pay_date=pay,raw_conflicting_fields=g['conflicting_fields']);variants.append(a)
        support=g['current_original_support']
        if support:primary.append({'group_id':g['id'],'support_scope':support['kind'],**assess(g['code'],support['ex_date'],float(support['div_cash']),support['record_date'])})
    # Raw diagnostic groups are not an event registry: retain canonical matching without forced merging.
    canonical_matches=[]
    for e in all_cash:
        matches=[r for r in variants if r['code']==e['ts_code'] and r['date']==day(e['ex_date']) and r['record_date']==day(e['record_date']) and r['pay_date']==day(e['pay_date']) and r['declared_cash']==float(e['cash_per_share'])]
        canonical_matches.append({'event_id':e['event_id'],'matching_groups':sorted({r['group_id'] for r in matches}),'matching_row_ids':sorted({rid for r in matches for rid in r['row_ids']})})
    full_path=next(snap.glob('proofs/*_full_scope_identity_audit.json'));gate_path=next(snap.glob('proofs/*_base_actions_gate.json'));full=read_json(full_path);gate=read_json(gate_path)
    assert file_hash(gate_path)==full['source_gate_sha256']
    legacy=root/'provenance';original=legacy/'adaptive_etf_rotation_ten_base_actions.py';assert file_hash(original)==gate['code_sha256']
    text=original.read_text(encoding='utf-8');assert 'float(previous_close) - float(pre_close) - cash.get(day, 0.0)' in text and '0.001 + 1e-9' in text
    contract={'original_capture_code_hash_matches':True,'capture_sha256':file_hash(original),'full_scope_script_current_hash':file_hash(legacy/'adaptive_etf_rotation_ten_base_actions_full_scope.py'),'full_scope_historical_code_hash_available':False,
     'full_scope_source_gate_hash_matches':True,'full_scope_old_counts':full['counts'],'old_equation':gate['raw_price_identity_audit']['equation'],'old_tolerance':gate['raw_price_identity_audit']['tolerance_cny_per_share'],'legacy_modules_executed':False}
    old_comparisons=[]
    for code,checks in gate['raw_price_identity_audit']['by_code'].items():
        for old in checks['non_tick_mismatches']:
            new=assess(code,old['date'],old['declared_cash']);same_values=new.get('previous_close')==old['previous_close'] and new.get('pre_close')==old['pre_close']
            old_comparisons.append({'code':code,'date':day(old['date']),'old_kind':'sparse_gate','old':old,'new':new,'actual_price_values_changed':not same_values,'previous_session_changed':new.get('previous_session')!=day(old['previous_observed_date'])})
    daily_lookup={(r['code'],r['date']):r for r in daily};full_comparisons=[]
    for old in full['allkeys']:
        if old['status'] in ['within_one_tick','initial_empty_account_boundary_no_previous_session_in_panel']:continue
        d=day(old['date']);new=daily_lookup[(old['ts_code'],d)];full_comparisons.append({'old':old,'new':new})
    failures=[r for r in daily if r['status'] not in ['within_one_tick','first_window_day_without_predecessor']]
    summary={'actual_carriers':44,'formation_dates':1222,'market_input_cells_verified':cell_checks,'daily_comparisons':len(daily),'daily_status_counts':count(daily),'zero_volume_current_cells':int((frames['volume']==0).to_numpy().sum()),
     'base_precedence_overlap_field_differences':len(overlap),'canonical_cash_events':len(canonical),'canonical_event_status_counts':count(canonical),'canonical_events_without_raw_match':sum(not x['matching_row_ids'] for x in canonical_matches),'declared_share_events':len(all_splits),
     'material_groups':sum(g['material_to_window'] for g in groups),'unique_raw_variants':len(variants),'raw_variant_status_counts':count(variants),'primary_supported_comparisons':len(primary),'primary_supported_status_counts':count(primary),
     'old_sparse_failures_rechecked':len(old_comparisons),'old_sparse_quote_values_changed':sum(x['actual_price_values_changed'] for x in old_comparisons),'old_sparse_previous_session_changed':sum(x['previous_session_changed'] for x in old_comparisons),
     'old_full_scope_problem_keys':len(full_comparisons),'old_full_scope_new_status_counts':count([x['new'] for x in full_comparisons]),'decimal_numeric_comparisons':len(numeric_checks),'max_decimal_float_difference':max(numeric_checks,default=0.),
     'network_calls':0,'new_accounts':0,'candidate_designed':False,'source_ready_for_development':False,'event_history_complete':False,'immutable_first_vintage_certified':False}
    write_json(root/'source-coherence.json',{'summary':summary,'contract_review':contract,'unresolved_daily_pairs':failures,'canonical_event_comparisons':canonical,'canonical_raw_matches':canonical_matches,'raw_variant_comparisons':variants,'primary_supported_comparisons':primary,'declared_share_events':all_splits,
     'scope':'Actual saved source selection, no portfolio returns or complete prepare rerun. Zero cash outside observed canonical events is diagnostic only, not no-event certification.'})
    write_json(root/'old-new-source-differences.json',{'sparse_gate':old_comparisons,'full_scope':full_comparisons,'overlap_field_differences':overlap})
    print(json.dumps(summary,ensure_ascii=False))

if __name__=='__main__':main(sys.argv[1])
