"""Read back A203 books and source corrections, then append financial review."""
from copy import deepcopy
import json
from pathlib import Path
import shutil

import pandas as pd

from aer_development_evaluation import ref
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json, write_json, file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.core.evaluation import metrics
from quant_research.core.experiment import canonical_hash

ROOT=Path(__file__).resolve().parents[1]
INPUT=ROOT/'artifacts/aer-fx-quantity-development-v1'
OUT=ROOT/'artifacts/aer-fx-quantity-review-v1'
TRIAL='AER-FX-QUANTITY-DEVELOPMENT-54'


def main():
    ledger=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT);store=CentralStore()
    before=ledger.status()['state'];handoff=ledger.handoff(compact=True)
    assert before['lease'] is None and not handoff['pending_trials'] and handoff['new_trials']==54
    assert not OUT.exists()
    manifests={};verified=[]
    for name in ['aer-foreign-currency-source-v1','aer-foreign-currency-source-v2','aer-fx-source-gap-review-v1',
                 'aer-fx-quantity-development-v1','aer-history-v19','aer-history-v20']:
        path=ROOT/'artifacts'/name/'artifact_bundle.json';manifest=read_json(store.resolve(file_hash(path)))
        for member,obj in manifest['files'].items():
            assert file_hash(path.parent/member)==obj['sha256']
            assert store.resolve(obj['sha256']).stat().st_size==obj['byte_size']
        manifests[name]=manifest;verified.append({'bundle':name,'ref':ref(path),'members':len(manifest['files']),'nas_and_local_hashes_match':True})
    old=manifests['aer-foreign-currency-source-v1']['files'];new=manifests['aer-foreign-currency-source-v2']['files']
    assert old['aer_foreign_currency_source.py']['sha256']==new['original52-parser.py']['sha256']
    assert new['corrected-parser.py']['sha256']==file_hash(ROOT/'tools/aer_foreign_currency_source.py')
    for name in ['printed_fx_quantities.parquet','release_based_fx_quantities.parquet']:
        a=pd.read_parquet(store.resolve(old[name]['sha256']));b=pd.read_parquet(store.resolve(new[name]['sha256']))
        pd.testing.assert_frame_equal(a,b.loc[b.month.ne('2022-11')].reset_index(drop=True),check_exact=True)
    result=read_json(ROOT/'reports/aer-fx-quantity-development.json')
    accounts=read_json(INPUT/'accounts.json');audits=read_json(INPUT/'native-audits.json')
    design=read_json(INPUT/'design.json');manifest=manifests['aer-fx-quantity-development-v1']['files']
    assert design['plan']['required_instruments']=={r:['510300.SH','513500.SH'] for r in ['information','fixed_geography']}
    tables={};validations=[];participation={};cash={}
    for role,account in accounts.items():
        account_id=account['account_id'];prefix='run/accounts/'+account_id+'/'
        obj=manifest[prefix+'manifest.json'];assert obj['sha256']==account['manifest_sha256']
        am=read_json(store.resolve(obj['sha256']))
        assert am['identity']==account['identity'] and canonical_hash(am['identity'])==account_id
        assert len(am['tables'])==7 and audits[role]['status']=='passed'
        table={}
        for name,spec in am['tables'].items():
            assert spec['sha256']==manifest[prefix+spec['file']]['sha256']
            frame=pd.read_parquet(store.resolve(spec['sha256']))
            assert len(frame)==spec['rows'] and frame.columns.tolist()==spec['columns'];table[name]=frame
        daily=table['daily_equity'].set_index('trade_date');tables[role]=table
        held=table['holding_ledger'].groupby('trade_date').market_value_cny.sum().reindex(daily.index,fill_value=0.)
        accounting_error=float((held+daily.cash_cny+daily.receivable_cny-daily.nav_cny).abs().max());assert accounting_error<1e-7
        observed=metrics(daily.daily_return.to_numpy())
        metric_error=max(abs(float(v)-float(result['development_metrics'][role][k])) for k,v in observed.items());assert metric_error<1e-12
        wealth_error=abs(50000.*float((1.+daily.daily_return).prod())-float(daily.nav_cny.iloc[-1]));assert wealth_error<1e-7
        cash[role]=float(daily.cash_weight.mean())
        validations.append({'role':role,'account_id':account_id,'nas_tables_read':7,'identity_verified':True,
            'metric_max_difference':metric_error,'accounting_max_error_cny':accounting_error,'compounded_nav_error_cny':wealth_error,
            'opening_tradability_certified':audits[role]['capacity']['opening_tradability_certified']})
        if role.startswith('deployed:'):continue
        name=role.split(':')[0]
        receipt=pd.read_parquet(store.resolve(manifest['receipt-'+name+'.parquet']['sha256'])).set_index('formation_date')
        active=(~receipt.warmup_base_fallback).shift(1,fill_value=False).reindex(daily.index,fill_value=False)
        active_dates=active.index[active];rows=[]
        for code in design['plan']['required_instruments'][name]:
            holdings=table['holding_ledger'];orders=table['order_ledger']
            selected=holdings.loc[holdings.trade_date.isin(active_dates)&holdings.ts_code.eq(code)&holdings.shares.gt(0)&holdings.market_value_cny.gt(0)]
            buys=orders.loc[orders.trade_date.isin(active_dates)&orders.ts_code.eq(code)&orders.filled_shares.gt(0)]
            assert len(selected)>0 and len(buys)>0, 'Required A203 instrument only implemented during Base fallback'
            rows.append({'instrument':code,'holding_days_on_mechanism_execution_dates':int(selected.trade_date.nunique()),
                'buy_fills_on_mechanism_execution_dates':len(buys),'passed':True})
        participation[role]={'mechanism_execution_dates':int(active.sum()),'instruments':rows,
            'scope':'Original normal/cost T+1 decision receipt, no new target or account replay; whole-portfolio holdings, not a separable synthetic basket.'}
    prior=ROOT/'artifacts/aer-ready-base-v3';prior_refs=read_json(prior/'accounts.json')
    prior_manifest=read_json(store.resolve(file_hash(prior/'artifact_bundle.json')));parity=[]
    for variant in ['normal','cost']:
        old_id=prior_refs['2021-07-01_2023-12-29:'+variant]['account_id']
        old_obj=prior_manifest['files']['run/accounts/'+old_id+'/daily_equity.parquet']
        a=pd.read_parquet(store.resolve(old_obj['sha256']));b=tables['deployed:'+variant]['daily_equity']
        current_id=accounts['deployed:'+variant]['account_id']
        assert a.item_id.unique().tolist()==[old_id] and b.item_id.unique().tolist()==[current_id]
        pd.testing.assert_frame_equal(a.drop(columns='item_id'),b.drop(columns='item_id'),check_exact=True)
        parity.append({'variant':variant,'old_account_id':old_id,'current_account_id':current_id,
            'only_excluded_identifier':'item_id','all_other_daily_columns_exactly_equal':True})
    assert len(validations)==6 and all(g['passed'] is False for g in result['result']['gates'].values())
    financial={'source_readback':verified,'source52_original_parser_and_failure_preserved':True,
        'prior_source_rows_unchanged':{'printed':62,'monthly':61},'native_account_validation':validations,
        'base_parity':parity,'mechanism_period_participation':participation,'mean_cash_weights':cash,
        'full_candidate_return':None,'deployment_qualified':False,'new_account_replays':0,
        'tests':{'source':3,'provider':2,'file_temporary_directories_created':False,
            'timing_fixture_correction':'Initial fixture expected a missing April publication to invalidate fresh Jan-Mar data before May release; expectation corrected to first visible nonadjacent triple on June15. Strategy code and design unchanged.'}}
    OUT.mkdir();write_json(OUT/'financial-readback.json',financial)
    projection=['AGENTS.md','docs/adaptive-etf-data-ready-continuation.md','docs/agent-handoff.md','docs/development-plan.md',
        'docs/adaptive-etf-fx-quantity-development.md','reports/aer-foreign-currency-source.json','reports/aer-foreign-currency-reopen.json',
        'reports/aer-fx-quantity-development.json','reports/aer-fx-quantity-review.md','tests/test_aer_foreign_currency_source.py',
        'tests/test_aer_fx_quantity.py','tools/aer_foreign_currency_source.py','tools/aer_foreign_currency_reopen.py',
        'tools/aer_fx_quantity_provider.py','tools/aer_fx_quantity_development.py','tools/aer_fx_quantity_review.py']
    for name in projection:
        target=OUT/'projection'/name;target.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(ROOT/name,target)
    bundle=store.freeze_tree(OUT);frozen=read_json(store.resolve(bundle['sha256']))
    for obj in frozen['files'].values():store.resolve(obj['sha256'])
    reflection=deepcopy(before['trials'][TRIAL]['reflection'])
    reflection.update({'trial_id':TRIAL,
        'observed':'All4 development power/MDE gates fail. Normal annual information-0.514%,Base+0.624%,fixedgeography-0.601%;both required instruments are held and bought outside Base fallback.',
        'explanation':'More US stock contribution than Base did not offset weaker China equity and reduced government-bond contribution. Fixed geography captures most ordinary behavior; its stressed-cost return is better. Quantity sign is not certified incremental information.',
        'asset_attribution':{'ref':ref(INPUT/'development-review.json'),'interpretation':'Normal US PnL666/332/813 CNY,China-2010/-1591/-2477,5112601159/2650/1452 for information/Base/control;net PnL already includes fees.'},
        'regime_attribution':{'ref':ref(INPUT/'development-review.json'),'interpretation':'Partial2021 beatsBase but notcontrol;2022 beatscontrol but notBase;2023 information7.33% trailsBase12.22% andcontrol8.22%.'},
        'bad_windows':{'ref':ref(INPUT/'development-review.json'),'interpretation':'Worst20-day ordinary active sums -1.964% vsBase inDec2022-Jan2023 and-.854% vscontrol inNov-Dec2023;descriptive,not independent compounded tests.'},
        'concentration':{'ref':ref(OUT/'financial-readback.json'),'interpretation':'Information normal average US5.13%,China19.06%,51126034.34% versus Base0.12%,16.98%,66.89%;cash and duration exposure differ despite the exante risk cap.'},
        'control_findings':{'ref':ref(OUT/'financial-readback.json'),'interpretation':'Both roles/costs have required buys/holdings on mechanism execution dates. Normal+0.087pp vscontrol is below1pp and coststressloses;allfour originalpowerfail.'},
        'information_clock':'Original PBOC quantities by23:59,three contiguous months,20session reads,62day latest-release age;multiple currencies/nonbanks/revisions remain,not causal corporate capital outflow. Opening depth unqualified.',
        'failure_boundary':'Stop exact A203 development;no full candidate return,retuning,signflip,capital increase,geography switch or future-confirmation claim. Preserve52 parser failure and53 correction.',
        'next_action':'Retain A203 and search a materially distinct source-ready mechanism. Do not repeat the same quantity allocation with a neighboring parameter or reinterpret Base-risk reduction as replacement qualification.',
        'learning_refs':[bundle]})
    ledger.reflect(reflection);after=ledger.status()['state']
    for key in ['used','exposures','confirmations','rounds','versions','active_version']:assert before[key]==after[key]
    for key,trial in before['trials'].items():
        excluded={'reflection','reflections'} if key==TRIAL else set()
        assert {k:v for k,v in trial.items() if k not in excluded}=={k:v for k,v in after['trials'][key].items() if k not in excluded}
    summary={'evidence_ref':bundle,'financial_readback':financial,'projection_members_verified':len(frozen['files']),
        'state_preservation_checked':True,'handoff':ledger.handoff(compact=True)}
    path=ROOT/'reports/aer-fx-quantity-review.json';write_json(path,summary)
    obj=store.stage_object(path);store.register_objects([obj]);assert read_json(store.resolve(obj['sha256']))==summary
    print(json.dumps({'evidence_ref':bundle,'source_members_verified':sum(x['members'] for x in verified),
        'native_accounts_verified':len(validations),'native_tables_verified':sum(x['nas_tables_read'] for x in validations),
        'mechanism_period_participation':participation,'handoff':summary['handoff']},ensure_ascii=False))


if __name__=='__main__':main()
