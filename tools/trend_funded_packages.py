"""Immutable ZIP books for many small independently funded trend sleeves."""
from hashlib import sha256
from io import BytesIO
from pathlib import Path
import json
import zipfile

import numpy as np
import pandas as pd

from quant_research.adapters.storage import json_value
from quant_research.core.experiment import canonical_hash
from trend_early_definitions import file_ref


class BookWriter:
    def __init__(self,path,identity):
        self.path=Path(path);assert not self.path.exists()
        self.path.parent.mkdir(parents=True,exist_ok=True)
        self.archive=zipfile.ZipFile(self.path,'x',compression=zipfile.ZIP_STORED)
        self.manifest=dict(schema='funded_sleeve_books.v1',identity=identity,accounts={},files={})

    def add(self,window,variant,tables,identity,audit):
        key=window+'/'+variant
        assert key not in self.manifest['accounts'] and audit['status']=='passed'
        restored={};refs={}
        for name,frame in tables.items():
            assert isinstance(frame,pd.DataFrame) and '/' not in name and '\\' not in name
            buffer=BytesIO();frame.to_parquet(buffer,index=False,compression='zstd')
            raw=buffer.getvalue();digest=sha256(raw).hexdigest()
            filename='accounts/'+key+'/'+name+'.parquet'
            self.archive.writestr(filename,raw)
            self.manifest['files'][filename]=digest
            refs[name]=dict(file=filename,sha256=digest,rows=len(frame),columns=list(frame))
            restored[name]=pd.read_parquet(BytesIO(raw))
        self.manifest['accounts'][key]=dict(identity=identity,identity_sha256=canonical_hash(identity),audit=audit,tables=refs)
        return restored

    def finish(self,summary):
        self.archive.writestr('summary.json',json.dumps(json_value(summary),ensure_ascii=False,sort_keys=True).encode('utf-8'))
        self.archive.writestr('manifest.json',json.dumps(json_value(self.manifest),ensure_ascii=False,sort_keys=True).encode('utf-8'))
        self.archive.close()
        with zipfile.ZipFile(self.path) as archive:
            assert set(archive.namelist())==set(self.manifest['files'])|{'summary.json','manifest.json'}
            assert len(archive.namelist())==len(set(archive.namelist()))
            for filename,digest in self.manifest['files'].items():
                assert sha256(archive.read(filename)).hexdigest()==digest
        return file_ref(self.path)


def load_book(archive,window,variant,*,expected_identity=None):
    manifest=json.loads(archive.read('manifest.json'))
    record=manifest['accounts'][window+'/'+variant]
    assert canonical_hash(record['identity'])==record['identity_sha256']
    if expected_identity is not None:assert record['identity']==expected_identity
    tables={}
    for name,reference in record['tables'].items():
        raw=archive.read(reference['file'])
        assert sha256(raw).hexdigest()==reference['sha256']==manifest['files'][reference['file']]
        frame=pd.read_parquet(BytesIO(raw))
        assert len(frame)==reference['rows'] and list(frame)==reference['columns']
        tables[name]=frame
    return tables,record


def aggregate_books(books,*,initial_cash=100000.):
    """Add CNY books with provenance; repeated exact sleeves remain separate funds."""
    assert books and len({sid for sid,_ in books})==len(books)
    dates=books[0][1]['daily_account'].trade_date.tolist()
    cash=sum(float(t['execution_contract'].iloc[0].initial_cash) for _,t in books)
    assert abs(cash-initial_cash)<1e-8
    contracts=[t['execution_contract'].iloc[0] for _,t in books]
    for contract in contracts:
        assert int(contract.delay)==int(contracts[0].delay) and float(contract.cost)==float(contracts[0].cost)
    accounts=[];positions=[];fills=[];actions=[]
    for sid,tables in books:
        assert tables['daily_account'].trade_date.tolist()==dates
        for bucket,name in [(accounts,'daily_account'),(positions,'positions'),(fills,'fills'),(actions,'corporate_actions')]:
            frame=tables[name].copy();frame.insert(0,'sleeve_id',sid);bucket.append(frame)
    columns=['cash_before','signed_fill_notional','cost','settlement_cashflow','cash_after','receivables','market_value','reported_nav','position_count']
    sleeve_accounts=pd.concat(accounts,ignore_index=True)
    daily=sleeve_accounts.groupby('trade_date',sort=True)[columns].sum().reset_index()
    daily['nav']=daily.reported_nav/initial_cash
    sleeve_positions=pd.concat(positions,ignore_index=True)
    grouped=sleeve_positions.groupby(['trade_date','ts_code'],sort=True)
    position=grouped[['position_before','position_adjustment','fill_quantity','position_after','market_value']].sum()
    assert grouped.close.nunique(dropna=False).le(1).all()
    position['close']=grouped.close.first()
    tables=dict(daily_account=daily,positions=position.reset_index(),
        fills=pd.concat(fills,ignore_index=True),corporate_actions=pd.concat(actions,ignore_index=True),
        sleeve_accounts=sleeve_accounts,sleeve_positions=sleeve_positions,
        execution_contract=pd.DataFrame([dict(initial_cash=initial_cash,delay=int(contracts[0].delay),cost=float(contracts[0].cost),
            engine_version='summed_funded_sleeves_v1',sleeves=len(books),
            funding='Fixed initial original family fractions and equal per-symbol CNY; no transfers.')]),
        daily_equity=pd.DataFrame(dict(trade_date=pd.to_datetime(daily.trade_date),equity=daily.reported_nav,
            daily_return=daily.reported_nav.pct_change().fillna(0.))))
    return tables,audit_aggregate(tables,books,initial_cash=initial_cash)


def audit_aggregate(tables,books,*,initial_cash=100000.):
    """Reconstruct totals from persisted child accounts and holdings separately."""
    assert len(books)==int(tables['execution_contract'].iloc[0].sleeves)
    assert abs(sum(float(t['execution_contract'].iloc[0].initial_cash) for _,t in books)-initial_cash)<1e-8
    daily=tables['daily_account'];dates=daily.trade_date.tolist()
    expected=np.zeros((len(dates),7))
    cols=['cash_before','cash_after','receivables','market_value','reported_nav','cost','settlement_cashflow']
    for sid,child in books:
        assert child['daily_account'].trade_date.tolist()==dates
        expected+=child['daily_account'][cols].to_numpy(dtype=float)
        observed=tables['sleeve_accounts'].query('sleeve_id == @sid')
        pd.testing.assert_frame_equal(observed[child['daily_account'].columns].reset_index(drop=True),child['daily_account'],check_dtype=False)
    difference=float(np.abs(daily[cols].to_numpy(dtype=float)-expected).max())
    assert difference<1e-7
    positions=tables['positions']
    by_date=positions.groupby('trade_date').market_value.sum().reindex(dates,fill_value=0.)
    np.testing.assert_allclose(by_date,daily.market_value,rtol=0,atol=1e-7)
    np.testing.assert_allclose(daily.reported_nav,daily.cash_after+daily.receivables+daily.market_value,rtol=0,atol=1e-7)
    assert daily.cash_after.ge(-1e-8).all() and abs(float(daily.reported_nav.iloc[0])-initial_cash)<1e-7
    np.testing.assert_allclose(tables['daily_equity'].daily_return,daily.reported_nav.pct_change().fillna(0.),rtol=0,atol=1e-12)
    from trend_review import attribute
    attribution,_=attribute(tables)
    return dict(status='passed',days=len(dates),sleeves=len(books),max_aggregation_error=difference,
        max_attribution_error=attribution['max_daily_nav_attribution_error'],
        scope='Sum of independently audited funded CNY sleeves; child books and alias identities remain required evidence.')
