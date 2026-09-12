"""Prepare source-scoped, exactly deduplicated funded sleeves; no returns."""
from pathlib import Path
import argparse
import json
import shutil

import numpy as np
import pandas as pd

from quant_research.core.experiment import canonical_hash
from trend_early_definitions import file_ref, read_reference


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--definitions',required=True)
    parser.add_argument('--admission',required=True)
    parser.add_argument('--out',required=True)
    args=parser.parse_args()
    out=Path(args.out);assert not out.exists();out.mkdir(parents=True)
    shutil.copyfile(__file__,out/Path(__file__).name)
    prepared=read_reference(file_ref(args.definitions))
    selection=read_reference(prepared['selection_ref'])
    latest=read_reference(file_ref(args.admission));gate=read_reference(latest['admission_ref'])
    assert gate['status']=='passed'
    runtime=read_reference(latest['runtime_ref'])
    assert file_ref(runtime['sources']['quotes']['path'])==runtime['sources']['quotes']
    quotes=pd.read_parquet(runtime['sources']['quotes']['path'])
    calendar=pd.DatetimeIndex(runtime['dates'])
    symbols=sorted({s for r in prepared['records'] for c in r['components'] for s in c['symbols']})
    source_records=[];cohorts=selection['cohorts']
    for symbol in symbols:
        raw=quotes[quotes.ts_code.eq(symbol)].sort_values('trade_date').copy()
        assert len(raw) and not raw.trade_date.duplicated().any()
        assert raw.listed_date.nunique()==1 and raw.listed_date.notna().all()
        listed=pd.Timestamp(raw.listed_date.iloc[0])
        retained_warmup_rows=int(raw.trade_date.lt(calendar[0]).sum())
        raw=raw[raw.trade_date.isin(calendar)].copy()
        expected=calendar[calendar>=listed]
        assert pd.DatetimeIndex(raw.trade_date).equals(expected), f'{symbol}: listed session gap'
        assert raw.source_admitted.eq(True).all(), f'{symbol}: source not admitted'
        assert np.isfinite(raw[['open','high','low','close','pre_close']]).all().all()
        assert raw[['open','high','low','close','pre_close']].gt(0).all().all()
        full=raw.set_index('trade_date').reindex(calendar)
        pre=full.index<listed
        assert full.loc[pre,['open','high','low','close','pre_close']].isna().all().all()
        full['pre_inception']=pre
        full['listed_date']=listed
        full['ts_code']=symbol
        full.loc[pre,'source_admitted']=True
        full.loc[pre,'valuation_only']=True
        full.loc[pre,'volume_shares']=0.
        # A pre-listing row is an explicit cash-only accounting state, with no
        # invented price or indicator observation. Its date proof is retained.
        full.rename_axis('trade_date').reset_index().to_parquet(out/(symbol+'-quotes.parquet'),index=False)
        observed=raw[raw.observed_close.notna()].set_index('trade_date')
        assert observed[['observed_open','observed_high','observed_low','observed_close','observed_adj_factor','observed_vol']].notna().all().all()
        signal=pd.DataFrame({name:observed['observed_'+name.lower()]*observed.observed_adj_factor
            for name in ['Open','High','Low','Close']},index=observed.index)
        # Original instrument_daily CLI bars use volume in hands. A constant
        # scaling is irrelevant to ratio indicators, but the original unit is
        # retained as part of the consumed input identity.
        signal['Volume']=observed.observed_vol
        assert signal.index.is_unique and signal.index.is_monotonic_increasing
        assert signal[['Open','High','Low','Close']].gt(0).all().all()
        signal.to_parquet(out/(symbol+'-signal.parquet'))
        source_records.append(dict(symbol=symbol,quotes_ref=file_ref(out/(symbol+'-quotes.parquet')),
            signal_ref=file_ref(out/(symbol+'-signal.parquet')),listed_date=str(listed.date()),
            prior_observed_rows_preserved_in_source=retained_warmup_rows,
            observed_bars=len(signal),pre_inception_cash_dates=int(pre.sum()),
            source_admission_ref=latest['admission_ref'],status='prepared_for_native_interface_admission'))
    exact={};hold={};records=[];code_refs={}
    for record in prepared['records']:
        mappings=[]
        for component in record['components']:
            for reference in component['code_refs']:
                if reference['path'] not in code_refs:
                    assert file_ref(reference['path'])==reference
                    code_refs[reference['path']]=reference
            for symbol in component['symbols']:
                identity=dict(strategy=component['strategy'],parameters=component['parameters'],
                    symbol=symbol,initial_cash=component['subaccount_initial_cash'],
                    exclusive_orders=component['native_exclusive_orders'])
                key=canonical_hash(identity)
                exact.setdefault(key,dict(sleeve_key=key,**identity))
                hold_identity=dict(symbol=symbol,initial_cash=identity['initial_cash'],
                    policy='First available close requests fully funded next-open buy; retry while empty; then hold issuer-adjusted shares and cash dividends.')
                hold_key=canonical_hash(hold_identity)
                hold.setdefault(hold_key,dict(sleeve_key=hold_key,**hold_identity))
                mappings.append(dict(component_id=component['component_id'],symbol=symbol,
                    initial_cash=identity['initial_cash'],sleeve_key=key,buy_hold_sleeve_key=hold_key))
        assert abs(sum(m['initial_cash'] for m in mappings)-100000.)<1e-8
        pool_symbols=list(dict.fromkeys(m['symbol'] for m in mappings));pool_hold=[]
        for symbol in pool_symbols:
            identity=dict(symbol=symbol,initial_cash=100000./len(pool_symbols),
                policy='First available close requests fully funded next-open buy; retry while empty; then hold issuer-adjusted shares and cash dividends.')
            key=canonical_hash(identity);hold.setdefault(key,dict(sleeve_key=key,**identity))
            pool_hold.append(dict(component_id='original_equal_weight_pool',symbol=symbol,initial_cash=identity['initial_cash'],buy_hold_sleeve_key=key))
        records.append(dict(definition_id=record['definition_id'],allocation_policy=record['allocation_policy'],
            components=[dict(component_id=c['component_id'],weight=c['weight']) for c in record['components']],
            sleeves=mappings,pool_buy_hold_sleeves=pool_hold,source_status='prepared_for_native_interface_admission',
            dynamic_source_status='requires_explicit_flow_or_account_state_admission' if record['allocation_policy'] else None,
            comparison='Actual deployed Base, cash and one equal-CNY buy-and-hold sleeve per original-pool symbol. Mixtures also retain same-family-funding hold controls; dynamic mixtures additionally require their same-sleeve static-weight account.',
            original_code_identity_qualified=record['historical_code_identity_qualified']))
    static_keys={m['sleeve_key'] for r in records if not r['allocation_policy'] for m in r['sleeves']}
    from web_api import backtest_standard_diagnostics
    from web_api.research_platform.family_mix_execution import common
    control_code_refs=[file_ref(backtest_standard_diagnostics.__file__),file_ref(common.__file__)]
    body=dict(schema='early_funded_workload_preparation.v2',definitions_ref=file_ref(args.definitions),
        selection_ref=prepared['selection_ref'],source_admission_ref=latest['admission_ref'],runtime_ref=latest['runtime_ref'],
        quotes_ref=runtime['sources']['quotes'],events_ref=runtime['sources']['events'],
        code_refs=[file_ref(__file__),*code_refs.values(),*control_code_refs],sources=source_records,records=records,
        original_control_proof=dict(code_refs=control_code_refs,
            finding='Original build_equal_weight_buy_hold_control averages normalized closes once per pool symbol; family mixtures reuse a component control. It does not split hold capital into family fractions. Its old common-overlap/truncated window and zero explicit execution costs remain historical proxy boundaries.',
            funded_translation='Use one100000/N-CNY sleeve per original pool symbol for the primary hold control across each full declared cohort. Preserve prelisting cash and actual costs. A separate same-family-funding hold control identifies any extra minimum-fee/lot cost caused by family splitting.'),
        unique_native_sleeves=list(exact.values()),unique_buy_hold_sleeves=list(hold.values()),cohorts=cohorts,
        counts=dict(definitions=len(records),static_definitions=sum(not r['allocation_policy'] for r in records),
            dynamic_definitions=sum(bool(r['allocation_policy']) for r in records),
            candidate_sleeve_combinations=len(exact),static_candidate_sleeve_combinations=len(static_keys),
            hold_sleeve_combinations=len(hold),native_sleeve_accounts_maximum=len(exact)*len(cohorts)*3,
            hold_sleeve_accounts_maximum=len(hold)*len(cohorts)*3,symbols=len(symbols)),
        source_admitted=False,candidate_returns_computed=0,
        equality_policy='Only exact effective strategy/parameters/symbol/initial cash/exclusive-order identities share computation; package identities additionally bind cohort, path, code and all source hashes.',
        initialization='Every sleeve starts empty at cohort formation_start. Native indicator warmup and trade state restart from the observed bars in that cohort. No terminal liquidation or inherited positions.',
        aggregation='Sum actual CNY cash, holdings, fees, entitlements and equity across funded sleeves; normalize only after summation. No averaging normalized returns.',
        boundary='This source/workload preparation is not the registered native-interface admission or candidate execution. Original historical code hashes and first-release vintages remain unverified.')
    (out/'preparation.json').write_text(json.dumps(body,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(body['counts'],ensure_ascii=False))


if __name__=='__main__':main()
