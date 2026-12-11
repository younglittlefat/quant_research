"""Verify actual source labels without treating the first label as timeless."""
from collections import Counter
from pathlib import Path
import pandas as pd

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import RunStore, read_json, write_json
from quant_research.continuity.session import reference

ROOT=Path(__file__).resolve().parents[3]
CHILD=Path('D:/git/quant-research-fire-ten-20261002-06')
RUN='research-7afc15b58d80462b8ad047f3257504db'
BATCH='fire-ten-rounds-20261002'
SOURCE=CHILD/'artifacts/research-sessions'/RUN
destination=ROOT/'reports'/BATCH/'receipts/round-06/financial-industry-scope-check-v2.json'
assert not destination.exists()
source_path=SOURCE/'source-frame-v2.parquet'
proof_path=SOURCE/'financial-common-proof.parquet'
source=pd.read_parquet(source_path)
proof=pd.read_parquet(proof_path)
labels=source[['ts_code','formation_date','industry','industry_name']].drop_duplicates()
assert not labels.duplicated(['ts_code','formation_date']).any()
both=proof.merge(labels.rename(columns={'formation_date':'formation'}),on=['ts_code','formation'],how='left',validate='many_to_one',indicator=True)
assert both._merge.eq('both').all() and len(both)==50439
label_sets=labels.groupby('ts_code').industry_name.agg(set)
financial_codes=set(label_sets.loc[label_sets.map(lambda s:'非银金融' in s)].index)
changing=sorted(c for c in financial_codes if len(label_sets[c])>1)
assert changing==['000935.SZ','600517.SH']
first_labels=source.drop_duplicates('ts_code').set_index('ts_code').industry_name
original_codes=set(first_labels.loc[first_labels.eq('非银金融')].index)
first_financial=labels.loc[labels.industry_name.eq('非银金融')].groupby('ts_code').formation_date.min()
store=CentralStore()
session,revision=store.get('research_session','bank_fire_cashflow/'+RUN)
comparisons={row['item_id']:row for row in session['comparisons']}
receipt_path=CHILD/'reports'/RUN/'receipts/classification-gap.json'
receipt=read_json(receipt_path)
parent_check=ROOT/'artifacts'/BATCH/'round06-changing-industry-holder-check.json'
refs=[reference(Path(__file__)),reference(source_path),reference(proof_path),reference(receipt_path),receipt['origin_ref'],
      reference(Path(__file__).with_name('round06_industry_scope.py')),
      reference(ROOT/'artifacts'/BATCH/'round06-industry-scope.stdout.txt'),reference(parent_check)]
rows=[]
for item,key,expected_n in [('FIRE74-02','cash_tax_refund',20),('FIRE74-03','cash_equivalent_scope',69),('FIRE74-04','equity_capital_dependence',56)]:
    path=SOURCE/'analysis'/item/'classification-gap.json'
    diagnostic=read_json(path)
    actual=both.loc[both.key.eq(key)]
    assert actual.formation.nunique()==len(diagnostic['formations'])==17
    counts=Counter()
    for formation in diagnostic['formations']:
        group=actual.loc[actual.formation.eq(pd.Timestamp(formation['formation']))]
        codes=sorted(group.loc[group.industry_name.eq('非银金融'),'ts_code'])
        assert len(group)==formation['pool_size'] and len(codes)==formation['nonbank_financial_count']
        assert codes==formation['codes']
        counts.update(codes)
    assert dict(counts)==diagnostic['source_code_formation_counts'] and len(counts)==expected_n
    comp=comparisons[item]
    assert set(comp['accounts'])==set(diagnostic['roles'])
    cache=RunStore(comp['account_root'])
    role_rows=[]
    for role,account in comp['accounts'].items():
        tables,_=cache.load_account(account['account_id'],account['identity'],required=True)
        positions=tables['positions'];held=positions.loc[positions.position_after.gt(0)]
        observed=diagnostic['roles'][role]
        assert observed['account_id']==account['account_id']
        old_codes=sorted(set(held.ts_code)&original_codes)
        assert old_codes==sorted(r['code'] for r in observed['codes'])
        for entry in observed['codes']:
            subset=positions.loc[positions.ts_code.eq(entry['code'])]
            assert int(subset.position_after.gt(0).sum())==entry['positive_quantity_sessions']
            assert abs(float(subset.pnl_contribution_cny.sum())-entry['net_contribution_cny'])<.01
            assert counts.get(entry['code'],0)==entry['source_pool_formations']
        assert abs(float(positions.loc[positions.ts_code.isin(old_codes),'pnl_contribution_cny'].sum())-observed['net_contribution_cny'])<.01
        codes=sorted(set(held.ts_code)&financial_codes)
        additional=sorted(set(codes)-set(old_codes))
        assert additional==(['000935.SZ'] if item=='FIRE74-04' and role.startswith('parent') else [])
        details=[]
        for code in codes:
            sub=positions.loc[positions.ts_code.eq(code)];h=sub.loc[sub.position_after.gt(0)]
            first=first_financial.loc[code]
            details.append({'code':code,'first_held':str(h.trade_date.min().date()),
                            'last_held':str(h.trade_date.max().date()),
                            'first_source_financial_label':str(first.date()),
                            'source_labels':sorted(label_sets[code]),
                            'positive_quantity_sessions':len(h),
                            'whole_code_net_contribution_cny':float(sub.pnl_contribution_cny.sum())})
            if code in additional:
                assert h.trade_date.min()>first
        total=float(positions.loc[positions.ts_code.isin(codes),'pnl_contribution_cny'].sum())
        role_rows.append({'role':role,'account_id':account['account_id'],'codes':details,
                          'omitted_by_original_first_label':additional,
                          'whole_code_net_contribution_cny':total})
    rows.append({'item':item,'source_labelled_codes':len(counts),'formations':17,'roles':role_rows})
    refs.append(reference(path))
archive=store.archive_evidence(refs,ROOT)
store.resolve_many(ref['sha256'] for ref in refs)
write_json(destination,{'status':'passed_with_linked_classification_correction','run_id':RUN,
                       'session_revision':revision,'frozen_source_rows_checked':50439,
                       'native_roles_checked':sum(len(row['roles']) for row in rows),'checks':rows,
                       'changing_nonbank_labels':changing,'parent_backtests':0,'refs':refs,'archive':archive,'NAS_readback':True,
                       'limitation':'Source pools are checked with their own formation-date labels. Attribution covers whole-cohort code PnL for codes with a financial label somewhere in the frozen window, not a contemporaneous industry-return decomposition. The only previously omitted held code is FIRE74-04 parent 000935; its five account holdings all start after its first financial source label. Historical industry truth remains uncertified.'})
ref=reference(destination)
store.archive_evidence([ref],ROOT)
store.resolve(ref['sha256'])
print('51 formation pools and 63 native roles checked; original first-label omission in five FIRE74-04 parent roles linked; NAS readback passed.',flush=True)
