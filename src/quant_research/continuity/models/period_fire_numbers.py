"""Original FIRE saved numerical loop, with verified inputs through spec.

This candidate is unadopted. The surrounding full M/N/PUBLIC admission and
all original downstream gates are still required before production use.
"""
import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd

STAGE_VERSION = 1


def read_saved_numbers(ctx, q):
    from quant_research.continuity.cell_spec import nas_output, pinned
    from quant_research.continuity.cell_pipeline import reference
    from quant_research.continuity.contracts import verify_ref
    from quant_research.core.experiment import canonical_hash

    assert q['author'] == '/root' and q['financial_replays'] == 0
    assert json.loads(pinned(ctx.stage['request_ref']).read_bytes()) == q
    inputs = json.loads(pinned(q['frozen_numeric_inputs_ref']).read_bytes())
    numeric = ctx.module('numeric')
    namespace = {name:getattr(numeric, name) for name in ('account_numbers', 'source_fp')}
    canonical = canonical_hash
    fifo_tax = ctx.function('fifo_tax') if 'fifo_tax' in ctx.spec['dependencies'] else numeric.fifo_tax
    provider, pc, accounts, cell_full, arc, period_plan, WIN = (
        inputs[name] for name in ('provider', 'pc', 'accounts', 'cell_full', 'arc', 'period_plan', 'window'))
    assert len(accounts) == inputs['expected_logical_roles']
    output = nas_output(q['output_root'])
    if ctx.spec['purpose'] == 'engineering_fixture':
        assert output.resolve().is_relative_to(nas_output(ctx.parameters['fixture_root']).resolve())
    assert not output.exists()
    allowed = [Path(path).resolve(strict=True) for path in inputs['allowed_input_roots']]
    exact_files = {str(Path(row['path']).resolve()):row for row in inputs['exact_extra_input_refs']}
    seen = {}
    content_manifest = None

    def ref(path):
        path = Path(path).resolve(strict=True)
        result = dict(path=str(path), sha256=hashlib.sha256(path.read_bytes()).hexdigest(), bytes=path.stat().st_size)
        seen[str(path)] = result
        return result

    def checked(value):
        assert type(value) is dict and set(value) in ({'path','sha256'}, {'path','sha256','bytes'})
        logical = Path(value['path']).resolve()
        exact_extra = str(logical) in exact_files and all(
            exact_files[str(logical)][key] == member for key,member in value.items())
        assert any(logical.is_relative_to(root) for root in allowed) or exact_extra
        # Existing evidence resolution preserves the frozen logical reference;
        # only explicitly pinned extra documents may use their NAS CAS object.
        path = logical if logical.is_file() else (
            verify_ref(value, ctx.workspace).resolve(strict=True) if exact_extra else logical)
        assert path.is_file()
        actual = ref(path)
        assert actual['sha256'] == value['sha256']
        assert 'bytes' not in value or actual['bytes'] == value['bytes']
        if content_manifest is not None and path.is_relative_to(Path(content_manifest['source_root'])):
            member=content_manifest['files'][path.relative_to(Path(content_manifest['source_root'])).as_posix()]
            assert actual['sha256']==member['sha256'] and actual['bytes']==member['byte_size']
        return path

    def read(value):
        return json.loads(checked(value).read_text('utf-8-sig'))

    if inputs.get('M_content_manifest_ref'):
        content_manifest = read(inputs['M_content_manifest_ref'])
        assert content_manifest['schema'] == 'native_M_content_manifest_v1'
        manifest_root = Path(content_manifest['source_root']).resolve(strict=True)
        assert all(Path(row['root']).resolve(strict=True).is_relative_to(manifest_root)
                   for row in accounts.values())
        assert all(not Path(name).is_absolute() and '..' not in Path(name).parts
                   for name in content_manifest['files'])

    output.mkdir(parents=True)
    def put(name, value):
        target = output/name
        assert not target.exists()
        target.write_text(json.dumps(numeric.clean(value), ensure_ascii=False, indent=2, allow_nan=False)+'\n', encoding='utf8')

    marketroot=Path(provider['config']['snapshot_root'])/'fire';mr=ref(marketroot/'manifest.json');manifest=read(mr)
    market_files={k:checked({'path':str(marketroot/v['file']),'sha256':v['sha256']}) for k,v in manifest['entries'].items()}
    checked(manifest['protocol_ref']);market=read(ref(market_files['market.json']))
    exchange=read(provider['config']['share_exchange_ref']);market['_saved_exchange_definition']=exchange['event']
    for key in ('protocol_ref','source_ref','market_admission_ref'):checked(exchange[key])
    phase='all_original_ten_tables';results={};tablemap=[];readbacks=[]
    with np.load(market_files['quotes.npz'],allow_pickle=False) as z:
        quotes={k:z[k] for k in ('open','adv20','volume','close','up_limit','down_limit')}
        cal=pd.DatetimeIndex(market['calendar']);sessions=cal[(cal>=WIN['start'])&(cal<=WIN['end'])].strftime('%Y-%m-%d').tolist()
        assert len(sessions)==pc['sessions'] and sessions[0]==WIN['start'] and sessions[-1]==WIN['end']
        for role,row in accounts.items():
            aid=row['account_id'];identity=row['identity'];assert canonical(identity)==aid
            assert identity['initial_cash']==1000000.0 and identity['account_window']==WIN and identity['execution_units']=='a_share_board_v1'
            assert identity['sources']['fire']==canonical(manifest)
            jobs=[j for j in cell_full['account_jobs'] if j[0]==(role[5:] if role.startswith('base:') else role)]
            assert len(jobs)==1;job=jobs[0]
            assert (identity['cost'],identity['delay'],identity['withdrawal'])==tuple(job[2:])
            proof=pc['Base'] if role.startswith('base:') else next(v for v in pc['directions'] if v['role']==job[1])
            root=Path(row['root']);mp=checked({'path':str(root/'accounts'/aid/'manifest.json'),'sha256':row['manifest_sha256']});man=read(ref(mp))
            assert man['identity']==identity and man['audit']['status']==man['audit']['sources']['status']==man['audit']['share_exchange']['status']=='passed'
            if identity.get('implementation_check'):assert man['audit']['implementation']['status']=='passed'
            rbroot=Path(arc['readback'])/'campaign/_accounts/accounts'/aid
            assert ref(rbroot/'manifest.json')['sha256']==ref(mp)['sha256']
            books={}
            for name,v in man['tables'].items():
                p=checked({'path':str(mp.parent/v['file']),'sha256':v['sha256']})
                rb=checked({'path':str(rbroot/v['file']),'sha256':v['sha256']});assert p.stat().st_size==rb.stat().st_size
                f=pd.read_parquet(p);assert len(f)==v['rows'] and list(f.columns)==v['columns'];books[name]=f
                tablemap.append({'role':role,'account_id':aid,'table':name,'rows':len(f),'columns':list(f.columns),
                    'actual_raw_ref':ref(p),'readback_ref':ref(rb),'ordered_frame_sha256':hashlib.sha256(pd.util.hash_pandas_object(f,index=True).values.tobytes()).hexdigest()})
                readbacks.append({'role':role,'table':name,'original_ref':ref(p),'readback_ref':ref(rb),'SHA_bytes_equal':True})
            assert set(books)=={'daily_equity','positions','orders','accounting','targets','frozen_targets','formation_receipt','corporate_actions','tax_ledger','share_exchange_ledger'}
            eq,ac,pos=books['daily_equity'],books['accounting'],books['positions']
            assert ac.iloc[0].cash_before==1000000.0 and pos.loc[pos.trade_date.eq(eq.trade_date.iloc[0]),'position_before'].eq(0).all()
            numbers=namespace['account_numbers'](books,identity,sessions,market,quotes)
            numbers.pop('frozen_targets');numbers.pop('formation_receipt')
            ft,fr=books['frozen_targets'],books['formation_receipt']
            assert namespace['source_fp'](ft)==proof['targets'] and namespace['source_fp'](fr)==proof['receipt']
            pd.testing.assert_frame_equal(ft,pd.read_parquet(checked(proof['cropped_targets_ref'])),check_exact=True)
            pd.testing.assert_frame_equal(fr,pd.read_parquet(checked(proof['cropped_receipt_ref'])),check_exact=True)
            forms=sorted(pd.to_datetime(ft.formation_date).dt.strftime('%Y-%m-%d').unique())
            if not role.startswith('base:'):
                assert forms==proof['decisions'] and [str(pd.Timestamp(v).date()) for v in identity['decision_dates']]==proof['decisions']
            assert pd.to_datetime(eq.trade_date).dt.strftime('%Y-%m-%d').tolist()==sessions
            numbers['saved_formation_dates']=forms;numbers['saved_receipt_rows']=len(fr)
            numbers['machine_FIFO_tax_read']=fifo_tax(books,market);numbers['saved_audit']=man['audit']
            fills=books['orders'];signed=(fills.fill_quantity*fills.execution_price).groupby(fills.trade_date).sum().reindex(eq.trade_date,fill_value=0)
            costs=(fills.fee_cny+fills.dividend_tax_cny).groupby(fills.trade_date).sum().reindex(eq.trade_date,fill_value=0)
            tax_frame=books['tax_ledger']
            if len(tax_frame)==0 and list(tax_frame.columns)==[]:
                tax_day=pd.Series(0.0,index=eq.trade_date)
            else:
                assert {'trade_date','tax_cny'}<=set(tax_frame.columns),'Unsupported nonempty tax ledger bridge schema'
                tax_day=tax_frame.groupby('trade_date').tax_cny.sum().reindex(eq.trade_date,fill_value=0)
            order_tax=fills.groupby('trade_date').dividend_tax_cny.sum().reindex(eq.trade_date,fill_value=0)
            numbers['bridges']['daily_signed_order_notional']=float(np.max(np.abs(signed.to_numpy()-ac.signed_fill_notional.to_numpy()),initial=0))
            numbers['bridges']['daily_order_cost']=float(np.max(np.abs(costs.to_numpy()-ac.cost.to_numpy()),initial=0))
            numbers['bridges']['daily_tax_order']=float(np.max(np.abs(tax_day.to_numpy()-order_tax.to_numpy()),initial=0))
            assert max(numbers['bridges'].values())<1e-6
            joined=fills.merge(books['targets'],on='target_id',suffixes=('_order','_target'),validate='one_to_one',sort=False)
            assert len(joined)==len(fills)
            for key in ('trade_date','formation','ts_code','requested_quantity','reason'):assert joined[key+'_order'].equals(joined[key+'_target'])
            numbers['order_target_join_all_rows_exact']=True
            pnl=pos.groupby('trade_date').pnl_contribution_cny.sum().reindex(eq.trade_date,fill_value=0);regimes={}
            for regime in period_plan['regimes']:
                ix=eq.trade_date.ge(pd.Timestamp(regime['start']))&eq.trade_date.le(pd.Timestamp(regime['end']))
                if ix.any():
                    f=eq[ix];regimes[regime['id']]={'original_definition':regime,'sessions':len(f),'return':float((1+f.daily_return).prod()-1),
                        'net_PNL':float(pnl.loc[f.trade_date].sum()),'withdrawal':float(f.withdrawal_cny.sum()),'cost':float(f.cost_cny.sum()),
                        'asset_net':pos[pos.trade_date.isin(f.trade_date)].groupby('ts_code').pnl_contribution_cny.sum().to_dict()}
            assert sum(v['sessions'] for v in regimes.values())==len(sessions)
            numbers['original_regimes']=regimes;numbers['human_review_authored']=False;results[role]=numbers
    put('account-numbers.json',results);put('all-ten-table-read-index.json',tablemap);put('raw-readback-refs.json',readbacks)

    return dict(status='passed_original_FIRE_saved_numeric_loop_only',
                output_refs={name:reference(output/name) for name in (
                    'account-numbers.json','all-ten-table-read-index.json','raw-readback-refs.json')},
                input_refs=list(seen.values()), logical_roles=len(results),
                table_slots=len(tablemap), financial_replays=0, production_admitted=False)
