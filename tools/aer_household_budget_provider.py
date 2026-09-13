"""A215 reported household expenditure/income allocation with a fixed control."""
from decimal import Decimal
import numpy as np
import pandas as pd
from quant_research.continuity.contracts import require,verify_ref
from quant_research.lanes import aer_actual

EQUITY='159928.SZ';BOND='511260.SH';ROLES=['information','fixed_consumption']


def signal(records,cutoff):
    visible=[r for r in records if pd.Timestamp(r['available_at'])<=cutoff]
    if not visible:return None
    current=max(visible,key=lambda r:r['period']);release=pd.Timestamp(current['release_at'])
    age=(cutoff.tz_convert('Asia/Shanghai').date()-release.tz_convert('Asia/Shanghai').date()).days
    if not 0<=age<=120:return None
    income=Decimal(str(current['row_01_yuan']));spending=Decimal(str(current['row_11_yuan']))
    require(income.is_finite() and spending.is_finite() and income>0 and spending>=0,'A215 invalid original household amount')
    fraction=min(Decimal(1),spending/income)
    return {'information_fraction':float(fraction),'fixed_consumption_fraction':.5,'reported_income_yuan':float(income),'reported_spending_yuan':float(spending),
        'source_period':current['period'],'period_basis':current['period_basis'],'source_available_at':pd.Timestamp(current['available_at']),
        'primary_original_sha256':current['primary_sha256'],'clock_original_sha256':current['clock_sha256'],'publication_age_days':age}


def generate(base,returns,observed,records):
    require({EQUITY,BOND}<=set(base),'A215 required carrier absent')
    require(len({r['period'] for r in records})==len(records),'A215 duplicate report period')
    for r in records:
        require(all(pd.Timestamp(r[k]).tzinfo is not None for k in ['release_at','available_at','version_available_at']),'A215 requires aware original clocks')
        require(pd.Timestamp(r['available_at'])==pd.Timestamp(r['release_at']),'A215 retained-page clock mismatch')
        expected='annual_with_self_consumption' if r['period'].endswith('Q4') else 'YTD_without_self_consumption'
        require(r['period_basis']==expected,'A215 original period basis mismatch')
    outputs={r:base.copy()*0. for r in ROLES};receipts=[]
    returns=returns.reindex(columns=base.columns);observed=observed.reindex(columns=base.columns)
    for date in base.index:
        b=base.loc[date].to_numpy(float);cutoff=(date+pd.Timedelta(hours=23,minutes=59)).tz_localize('Asia/Shanghai')
        selected=signal(records,cutoff);risk=returns.loc[:date].tail(63);seen=observed.loc[:date].tail(63)
        ready=(len(risk)==63 and np.isfinite(risk.to_numpy()).all() and seen.index.equals(risk.index) and not seen.isna().any().any() and bool(seen[[EQUITY,BOND]].all().all()))
        row={'formation_date':date,'cutoff':cutoff,'source_available':selected is not None,'risk_ready':ready,'base_fallback':selected is None or not ready}
        if selected is not None:row.update(selected)
        if row['base_fallback']:
            for role in ROLES:outputs[role].loc[date]=b
            receipts.append(row);continue
        covariance=risk.cov().to_numpy();sigma=lambda w:float(np.sqrt(max(0.,w@covariance@w)))
        base_vol=sigma(b);row['base_exante_vol']=base_vol*np.sqrt(252)
        for role in ROLES:
            p=selected[role+'_fraction'];raw=.8*b
            raw[base.columns.get_loc(EQUITY)]+=.2*b.sum()*p;raw[base.columns.get_loc(BOND)]+=.2*b.sum()*(1.-p)
            vol=sigma(raw);weights=raw*(min(1.,base_vol/vol) if vol>1e-14 else 0.)
            require(weights.min()>=-1e-12 and weights.sum()<=b.sum()+1e-10,'A215 gross/long-only failure')
            require(sigma(weights)<=base_vol+1e-12,'A215 exante risk exceeds Base')
            outputs[role].loc[date]=weights;row[role+'_exante_vol']=sigma(weights)*np.sqrt(252)
        receipts.append(row)
    return outputs,pd.DataFrame(receipts)


def prepare(request):
    config=request['config'];prepared=aer_actual.prepare(request)
    def panel(key):
        frame=pd.read_parquet(verify_ref(config[key],request['workspace']));frame.trade_date=pd.to_datetime(frame.trade_date);return frame.set_index('trade_date')
    source=pd.read_parquet(verify_ref(config['household_report_ref'],request['workspace']))
    outputs,receipt=generate(prepared['targets'],panel('risk_returns_ref'),panel('observed_ref'),source.to_dict('records'))
    role=config['role'];require(role in outputs,'Unknown A215 role');receipt['role']=role
    receipt['information_clock']='Latest Source164 report byownpagepublication at23:59Shanghai;age<=120days,T+1firstprint. Annual/YTDself-consumption differs. Captured-versionhistoricalcoverage0;no immutablefirstvintage orproductionqualification.'
    prepared.update(targets=outputs[role],details={'decisions':prepared['sessions'],'receipt':receipt});return prepared
