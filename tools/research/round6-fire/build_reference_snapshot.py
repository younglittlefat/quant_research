"""Build the small actual-carrier market from frozen raw rows and issuer rules."""
from pathlib import Path
import json
import copy
import numpy as np
import pandas as pd

from quant_research.adapters.storage import Snapshot, file_hash, read_json, write_json
from quant_research.adapters.market_inputs import load_fire_market, stock_actions

ROOT = Path(__file__).resolve().parents[3]
MAIN = Path('D:/git/quant-research/artifacts/research-efficiency-round6')
RAW = MAIN/'fire-2026-raw'
EXTRA = MAIN/'fire-2026-raw-extra'
OUT = ROOT/'artifacts/round6-fire/reference-snapshot-v2/fire'
OLD = Path('D:/bt_shared_data/quant_research/round5-fire-snapshots-v3/fire')


def frame(name):
    return pd.concat([pd.read_parquet(p/name) for p in (RAW, EXTRA)], ignore_index=True)


def main():
    if (OUT/'manifest.json').exists():
        raise RuntimeError('immutable source exists; restore or use explicit corrected version')
    OUT.mkdir(parents=True, exist_ok=True)
    old = load_fire_market(Snapshot(OLD))
    q = frame('quotes.parquet').sort_values(['ts_code','trade_date']).copy()
    q.trade_date = pd.to_datetime(q.trade_date)
    for field in ('open_price','close_price','pre_close','volume','amount','adj_factor'):
        q[field] = pd.to_numeric(q[field], errors='coerce').astype(float)
    assert not q.duplicated(['trade_date','ts_code']).any()
    q['adv20'] = (q.amount*1000).groupby(q.ts_code).transform(lambda x:x.rolling(20,min_periods=20).mean().shift())
    stocks = set(q.loc[q.data_type.eq('stock'),'ts_code'])
    codes = sorted(q.ts_code.unique())
    days = pd.DatetimeIndex(sorted(q.loc[q.ts_code.isin(stocks),'trade_date'].unique()))
    arrays = {field:q.pivot(index='trade_date',columns='ts_code',values=column).reindex(index=days,columns=codes).to_numpy(float)
        for field,column in [('open','open_price'),('close','close_price'),('pre_close','pre_close'),('volume','volume'),('adv20','adv20')]}
    limits = frame('limits.parquet'); limits.trade_date = pd.to_datetime(limits.trade_date)
    assert not limits.duplicated(['trade_date','ts_code']).any()
    for field in ('up_limit','down_limit'):
        limits[field] = pd.to_numeric(limits[field], errors='coerce')
        arrays[field] = limits.pivot(index='trade_date',columns='ts_code',values=field).reindex(index=days,columns=codes).to_numpy(float)
    comparisons = []
    for code in sorted(set(codes)&set(old.codes)):
        for field in arrays:
            previous = old.arrays[field][:,old.code_index[code]]
            current = arrays[field][days.get_indexer(old.calendar),codes.index(code)]
            mask = np.isfinite(previous)&np.isfinite(current)
            differences = np.abs(previous[mask]-current[mask])
            row = {'code':code,'field':field,'cells':int(mask.sum()),
                'missing_difference':int((np.isnan(previous)!=np.isnan(current)).sum()),
                'max_abs':float(differences.max()) if len(differences) else 0.,
                'agrees_1e_minus_10_relative':bool(np.allclose(previous,current,rtol=1e-10,atol=1e-8,equal_nan=True))}
            comparisons.append(row)
    write_json(OUT/'old-comparison.json', comparisons)
    # Legacy exchange-fund limit rows were deliberately unused by the old
    # execution model; source admission compares actual stock-limit semantics.
    relevant = [r for r in comparisons if (r['field'] not in ('up_limit','down_limit') or r['code'] in stocks)
                and not (r['field']=='pre_close' and r['code'] in stocks)]
    # SQL lacks2018 stock limits that the old native snapshot already verifies.
    # No conflicting finite cells can pass; preserve the old source, do not fill
    # from an invented price-band formula. Stock pre_close is unused by engine.
    old_native_limit_reuse=[r for r in relevant if r['field'] in ('up_limit','down_limit')
                           and r['missing_difference'] and r['max_abs']==0.]
    rounded_fund_inputs=[r for r in relevant if r['code'] not in stocks and not r['missing_difference']
        and ((r['field']=='volume' and r['max_abs']<1.) or (r['field']=='adv20' and r['max_abs']<=5.))]
    relevant=[r for r in relevant if r not in old_native_limit_reuse and r not in rounded_fund_inputs]
    write_json(OUT/'source-adjudication.json',{'old_native_limits_preserved':old_native_limit_reuse,
        'stock_pre_close':'native old stock cells deliberately absent and unused; preserve old bytes',
        'fund_precision':'SQL volume integral hands and amount two decimals; observed differences within quantization. All old native cells remain exact. New2026 SQL retains its actual precision; no synthetic precision added.',
        'observed_rounding':rounded_fund_inputs,
        'new_ADV_error_bound_cny':5.,'max_participation_cap_amount_rounding_cny':.05,
        'native_probe':'511010 recovered; two511260 proxy timeouts retained. Not a reason to re-download all unrelated history.'})
    if any(not r['agrees_1e_minus_10_relative'] for r in relevant):
        write_json(OUT/'source-differences.json',[r for r in relevant if not r['agrees_1e_minus_10_relative']])
        raise RuntimeError('old raw source differs; adjudicate before preserving or replacing old rows')
    # Reuse exactly the old verified historical bytes at common codes. New
    # rows retain missing/zero semantics; no fill or pre-listing history.
    for code in set(codes)&set(old.codes):
        for field in arrays:
            if field in ('up_limit','down_limit') and code not in stocks:
                continue
            arrays[field][days.get_indexer(old.calendar),codes.index(code)] = old.arrays[field][:,old.code_index[code]]
    stock_raw = frame('stock_dividends.parquet')
    stock_raw = stock_raw[pd.to_datetime(stock_raw.ex_date,errors='coerce')>old.calendar.max()]
    new_actions, issues = stock_actions(stock_raw,days,stocks)
    actions = [copy.deepcopy(e) for e in old.actions if e['ts_code'] in codes]
    actions.extend(new_actions)
    fund_refs = []
    fund_events = []
    adjudications = read_json(RAW/'issuer/adjudication.json')
    for p in [*sorted((RAW/'provider').glob('*-fund_div.json')), *sorted((EXTRA/'provider').glob('*-fund_div.json'))]:
        fund_refs.append({'path':str(p),'sha256':file_hash(p)})
        obj = read_json(p)
        for r in obj['data']:
            ex = pd.to_datetime(r.get('ex_date'),errors='coerce')
            if pd.isna(ex) or ex<days.min() or ex>days.max():
                continue
            code = r['ts_code']
            if code in old.codes and ex<=old.calendar.max():
                continue
            rec = pd.to_datetime(r.get('record_date'),errors='coerce')
            pay = pd.to_datetime(r.get('pay_date'),errors='coerce')
            cash = float(r['div_cash'])
            exact = next((a for a in adjudications if a['ts_code']==code and pd.Timestamp(a['ex_date'])==ex),None)
            if exact:
                assert file_hash(exact['path'])==exact['sha256']
                rec,pay,cash = pd.Timestamp(exact['record_date']),pd.Timestamp(exact['pay_date']),exact['cash_per_share']
            if pd.isna(rec) or pd.isna(pay) or not rec<ex<=pay or not np.isfinite(cash) or cash<0:
                issues.append({'ts_code':code,'record_date':str(rec),'ex_date':str(ex),'error':'unresolved new fund chronology/amount'})
                continue
            at = days.searchsorted(pay)
            fund_events.append({'event_id':f'{code}:fund:{rec.date()}:{ex.date()}', 'ts_code':code,
                'record_date':rec,'ex_date':ex,'pay_date':pay,'pay_session':days[at] if at<len(days) else pay,
                'cash_per_share':cash,'share_ratio':0.,'share_available_date':ex,'taxable_bonus_per_share':0.})
    # Distinct actual entitlement only. Never silently deduplicate differing values.
    by_identity = {}
    for event in fund_events:
        key=(event['ts_code'],event['record_date'],event['ex_date'])
        if key in by_identity:
            assert event==by_identity[key]
        by_identity[key]=event
    actions.extend(by_identity.values())
    suspensions = frame('suspensions.parquet'); suspensions.trade_date=pd.to_datetime(suspensions.trade_date)
    suspensions = {(r.trade_date,r.ts_code) for r in suspensions.itertuples() if r.suspend_type=='S'}
    obj={'calendar':[str(d.date()) for d in days], 'codes':codes,'stocks':sorted(stocks),
         'funds':sorted(set(codes)-stocks),'actions':actions,'action_issues':issues,
         'suspensions':[[str(d.date()),c] for d,c in sorted(suspensions)],'pauses':{},'delisted':{}}
    write_json(OUT/'market.json',obj)
    np.savez_compressed(OUT/'quotes.npz',**arrays)
    targets=pd.read_parquet(MAIN/'fire-2026-inputs/legacy-runtime/context-recovery-v2/expanded-targets.parquet')
    targets=targets[targets.strategy_id.eq('I9A3_exdiv_reentry_margin_veto')].drop(columns='strategy_id').reset_index(drop=True)
    targets.to_parquet(OUT/'base_targets.parquet',index=False)
    write_json(OUT/'source-admission.json',{'status':'conditional_current_vintage_descriptive',
        'common_old_raw_fields':'passed before exact-byte reuse','new_raw_quote_fill':False,
        'requested_last':'2026-09-18','actual_last':str(days.max().date()),'action_issues':issues,
        'fund_raw_refs':fund_refs,'issuer_adjudication_ref':{'path':str(RAW/'issuer/adjudication.json'),'sha256':file_hash(RAW/'issuer/adjudication.json')},
        'limitations':['Current provider source not independent first vintage.',
            '511270 provider dividend latest20251230; official full catalogue unavailable, absence does not prove zero future distributions.',
            'Recovered historical target definitions each need pre-listing/PIT checks.']})
    entries={p.name:{'file':p.name,'sha256':file_hash(p)} for p in OUT.iterdir() if p.is_file()}
    write_json(OUT/'manifest.json',{'schema':'quant_snapshot.v1','domain':'fire','entries':entries,
        'source_run':'round6-native-reference-20260918','limitations':['Descriptive current-vintage; not independently certified first disclosure.']})
    market=load_fire_market(Snapshot(OUT))
    print(json.dumps({'snapshot':str(OUT),'days':len(days),'codes':len(codes),'actions':len(actions),'issues':issues,'source':Snapshot(OUT).identity}))


if __name__=='__main__':main()
