"""Check FIRE74 industry disclosure against frozen common pools and original books."""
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
destination=ROOT/'reports'/BATCH/'receipts/round-06/financial-industry-scope-check.json'
assert not destination.exists()
source_path=SOURCE/'source-frame-v2.parquet'
proof_path=SOURCE/'financial-common-proof.parquet'
source=pd.read_parquet(source_path)
proof=pd.read_parquet(proof_path)
columns=['ts_code','formation_date','industry','industry_name']
labels=source[columns].drop_duplicates()
assert not labels.duplicated(['ts_code','formation_date']).any()
labels=labels.rename(columns={'formation_date':'formation'})
both=proof.merge(labels,on=['ts_code','formation'],how='left',validate='many_to_one',indicator=True)
assert both._merge.eq('both').all()
assert len(both)==50439
# The claim is about labels in the frozen snapshot, not independently certified historical classifications.
by_code=source[['ts_code','industry','industry_name']].drop_duplicates()
assert not by_code.ts_code.duplicated().any()
financial_codes=set(by_code.loc[by_code.industry_name.eq('非银金融'),'ts_code'])
store=CentralStore()
session,revision=store.get('research_session','bank_fire_cashflow/'+RUN)
comparisons={row['item_id']:row for row in session['comparisons']}
receipt_path=CHILD/'reports'/RUN/'receipts/classification-gap.json'
receipt=read_json(receipt_path)
refs=[reference(Path(__file__)),reference(source_path),reference(proof_path),reference(receipt_path),receipt['origin_ref']]
rows=[]
for item,key,expected_n in [('FIRE74-02','cash_tax_refund',20),
                            ('FIRE74-03','cash_equivalent_scope',69),
                            ('FIRE74-04','equity_capital_dependence',56)]:
    path=SOURCE/'analysis'/item/'classification-gap.json'
    diagnostic=read_json(path)
    actual=both.loc[both.key.eq(key)]
    assert actual.formation.nunique()==len(diagnostic['formations'])==17
    counts=Counter()
    for formation in diagnostic['formations']:
        group=actual.loc[actual.formation.eq(pd.Timestamp(formation['formation']))]
        codes=sorted(group.loc[group.industry_name.eq('非银金融'),'ts_code'])
        assert len(group)==formation['pool_size']
        assert len(codes)==formation['nonbank_financial_count']
        assert codes==formation['codes']
        counts.update(codes)
    assert dict(counts)==diagnostic['source_code_formation_counts']
    assert len(counts)==expected_n
    comp=comparisons[item]
    assert set(comp['accounts'])==set(diagnostic['roles'])
    cache=RunStore(comp['account_root'])
    role_rows=[]
    for role,account in comp['accounts'].items():
        tables,_=cache.load_account(account['account_id'],account['identity'],required=True)
        positions=tables['positions']
        held=positions.loc[positions.position_after.gt(0)]
        codes=sorted(set(held.ts_code)&financial_codes)
        observed=diagnostic['roles'][role]
        assert observed['account_id']==account['account_id']
        assert codes==sorted(r['code'] for r in observed['codes'])
        for entry in observed['codes']:
            code=entry['code']
            subset=positions.loc[positions.ts_code.eq(code)]
            assert int(subset.position_after.gt(0).sum())==entry['positive_quantity_sessions']
            assert abs(float(subset.pnl_contribution_cny.sum())-entry['net_contribution_cny'])<.01
            assert counts.get(code,0)==entry['source_pool_formations']
        total=float(positions.loc[positions.ts_code.isin(codes),'pnl_contribution_cny'].sum())
        assert abs(total-observed['net_contribution_cny'])<.01
        role_rows.append({'role':role,'account_id':account['account_id'],'codes':codes,
                          'net_contribution_cny':total})
    rows.append({'item':item,'source_labelled_codes':len(counts),'formations':17,'roles':role_rows})
    refs.append(reference(path))
archive=store.archive_evidence(refs,ROOT)
store.resolve_many(ref['sha256'] for ref in refs)
write_json(destination,{'status':'passed_with_classification_limitation','run_id':RUN,
                       'session_revision':revision,'frozen_source_rows_checked':50439,
                       'native_roles_checked':sum(len(row['roles']) for row in rows),'checks':rows,
                       'parent_backtests':0,'refs':refs,'archive':archive,'NAS_readback':True,
                       'limitation':'Verified actual labels from the immutable snapshot and native holdings/contributions, not certified historical industry truth. No source, target, account or qualification changed.'})
ref=reference(destination)
store.archive_evidence([ref],ROOT)
store.resolve(ref['sha256'])
print('FIRE74 financial classification scope: 51 formation pools, 20/69/56 labelled codes and 63 native roles checked; NAS readback passed.',flush=True)
