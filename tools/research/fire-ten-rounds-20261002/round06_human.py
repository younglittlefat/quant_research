"""Seal FIRE74 economic reading, rights evidence, classification correction and Holm."""
from pathlib import Path
import pandas as pd

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import RunStore, file_hash, read_json, write_json
from quant_research.continuity.session import reference
from quant_research.core.evaluation import holm

ROOT=Path(__file__).resolve().parents[3]
CHILD=Path('D:/git/quant-research-fire-ten-20261002-06')
RUN='research-7afc15b58d80462b8ad047f3257504db'
BATCH='fire-ten-rounds-20261002'
SOURCE=CHILD/'artifacts/research-sessions'/RUN
REPORT=ROOT/'reports'/BATCH


def main():
    destination=REPORT/'receipts/round-06/human-interpretation-check.json'
    assert not destination.exists()
    proof_paths=[ROOT/'artifacts'/BATCH/f'round-06-{name}-metric-check.json' for name in ('first','remaining')]
    receipts=[read_json(path) for path in proof_paths]
    records=[row for receipt in receipts for row in receipt['records']]
    native={row['comparison']['item_id']:row for receipt in receipts for row in receipt['native_comparisons']}
    assert len(native)==5 and len(records)==125 and all(row['status']=='passed' for row in records)
    assert sum(row['nonBase_participation_checked'] for row in records)==100
    assert sum(row['cash_coverage_checked'] for row in records)==48
    store=CentralStore()
    session,revision=store.get('research_session','bank_fire_cashflow/'+RUN)
    comps={row['item_id']:row for row in session['comparisons']}
    reviews={'FIRE74-01':'review-v2.md','FIRE74-02':'review-classification-v3.md',
             'FIRE74-03':'review-classification-v3.md','FIRE74-04':'review-classification-v3.md','FIRE74-05':'review.md'}
    refs=[reference(Path(__file__)),reference(REPORT/'round-06-economic-interpretation.md')]
    refs.extend(reference(path) for path in proof_paths)
    for item,name in reviews.items():
        assert comps[item]['accounts']==native[item]['comparison']['accounts']
        path=CHILD/'reports'/RUN/'candidates'/item/name
        refs.append(reference(path))
        refs.extend(reference(path) for path in (SOURCE/'analysis'/item).glob('*.json'))
    industry_path=REPORT/'receipts/round-06/financial-industry-scope-check-v2.json'
    industry=read_json(industry_path)
    assert industry['native_roles_checked']==63
    for row in industry['checks']:
        path=SOURCE/'analysis'/row['item']/'classification-gap-v2.json'
        child=read_json(path)
        assert len(child['source_code_formation_counts'])==row['source_labelled_codes']
        for role in row['roles']:
            current=child['roles'][role['role']]
            assert current['account_id']==role['account_id']
            assert sorted(r['code'] for r in current['codes'])==sorted(r['code'] for r in role['codes'])
            assert abs(current['whole_window_net_code_contribution_cny']-role['whole_code_net_contribution_cny'])<.01
            mine={r['code']:r for r in role['codes']}
            for entry in current['codes']:
                actual=mine[entry['code']]
                assert entry['first_actual_positive_holding']==actual['first_held']
                assert entry['last_actual_positive_holding']==actual['last_held']
                assert entry['positive_quantity_sessions']==actual['positive_quantity_sessions']
                assert abs(entry['whole_window_net_code_contribution_cny']-actual['whole_code_net_contribution_cny'])<.01
        refs.append(reference(path))
    refs.append(reference(industry_path))
    holder_path=SOURCE/'analysis/FIRE74-04/issuer-holder-eligibility.json'
    holder=read_json(holder_path)
    assert len(holder['affected_accounts'])==10
    comp=comps['FIRE74-04'];cache=RunStore(comp['account_root'])
    holder_checks=[]
    for role,expected in holder['affected_accounts'].items():
        account=comp['accounts'][role]
        assert expected['account_id']==account['account_id']
        tables,_=cache.load_account(account['account_id'],account['identity'],required=True)
        p=tables['positions'];z=p.loc[p.position_after.gt(0)&p.market_value.eq(0)]
        assert len(z)==z.trade_date.nunique()==expected['zero_code_session_rows']==679
        assert set(z.ts_code)=={'002013.SZ'}
        record=expected['codes']['002013.SZ']
        buys=tables['orders'].loc[tables['orders'].ts_code.eq('002013.SZ')&tables['orders'].fill_quantity.gt(0)]
        assert str(buys.trade_date.min().date())==record['first_native_buy']
        for date,field in [('2022-10-26','quantity_at_2022_10_26_vote'),('2023-02-07','quantity_at_2023_02_07_record'),('2025-04-16','quantity_at_2025_04_16_record')]:
            quantity=p.loc[p.ts_code.eq('002013.SZ')&p.trade_date.eq(pd.Timestamp(date)),'position_after'].sum()
            assert quantity==record[field]
        if role=='candidate_withdrawal_cost':
            assert record['quantity_at_2022_10_26_vote']==3300
        if role=='candidate_withdrawal':
            forced=tables['daily_equity'].loc[tables['daily_equity'].forced_sale_count.gt(0)]
            assert len(forced)==1 and str(forced.trade_date.iloc[0].date())=='2025-09-01'
            assert abs(forced.cash_cny.iloc[0]-93681.01715)<.02
        holder_checks.append({'role':role,'account_id':account['account_id'],'record':record,
                              'legal_entitlement_confirmed':False})
    refs.append(reference(holder_path))
    first_actions=read_json(SOURCE/'analysis/FIRE74-01/company-action-note.json')
    fourth_actions=read_json(SOURCE/'analysis/FIRE74-04/company-action-note.json')
    assert {r['pdf_ref']['sha256'] for r in first_actions['originals']}=={r['pdf_ref']['sha256'] for r in fourth_actions['originals']}
    stats_path=CHILD/'reports'/RUN/'receipts/five-item-holm.json'
    stats=read_json(stats_path)
    assert stats['predeclared_items']==list(reviews)
    raw=[]
    for item in stats['predeclared_items']:
        path=SOURCE/'campaign'/item/'bank_fire_cashflow/items'/item/'result.json'
        result=read_json(path)
        assert result['item_id']==item
        raw.append(result['inference']['one_sided_p'])
        refs.append(reference(path))
    assert stats['raw_p']==raw and list(holm(raw))==stats['public_holm_adjusted_p']==[1.0]*5
    assert file_hash(ROOT/'src/quant_research/core/evaluation.py')==stats['evaluation_ref']['sha256']
    refs.extend([reference(stats_path),stats['evaluation_ref'],stats['plan_ref']])
    refs.extend(reference(path) for path in (CHILD/'reports'/RUN).rglob('*correction*.json'))
    refs=list({(ref['path'],ref['sha256']):ref for ref in refs}.values())
    archive=store.archive_evidence(refs,ROOT)
    store.resolve_many(ref['sha256'] for ref in refs)
    write_json(destination,{'status':'passed','run_id':RUN,'session_revision':revision,'human_reviews':reviews,
                           'native_roles':125,'native_period_summaries':250,'nonBase_participation':100,'cash_checks':48,
                           'industry_correction_matched':True,'fourth_item_holder_checks':holder_checks,
                           'first_item_holder_check_ref':reference(REPORT/'receipts/round-06/first-economic-review.json'),
                           'five_item_holm':stats,'formal_replacements':0,'new_certified_bases':0,'parent_backtests':0,
                           'conclusion':'All five current exact upgrade claims unsupported; partial descriptive differences retained. Current holders, classification corrections and original accounting limits constrain attribution; no account addback or replay.',
                           'refs':refs,'archive':archive,'NAS_readback':True})
    ref=reference(destination)
    store.archive_evidence([ref],ROOT)
    store.resolve(ref['sha256'])
    print('FIRE74 five human reviews, 125 role books, classification corrections, ten additional holders and common Holm verified; NAS readback passed.',flush=True)


if __name__=='__main__':
    main()
