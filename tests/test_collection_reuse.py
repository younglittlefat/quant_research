from pathlib import Path
import os
import numpy as np
import pandas as pd
import pytest
from quant_research.adapters.storage import ContentCache, collection_reuse, content_cache
from quant_research.adapters.storage import RunStore, Snapshot, write_json, file_hash
from quant_research.adapters.market_inputs import load_fire_market
from quant_research_signal_runtime.release import _import_closure


def test_scope_bound_eviction_and_cleanup():
    with collection_reuse(components=('source',)) as scope:
        with collection_reuse() as nested:
            assert nested is scope
        cache = ContentCache(10)
        cache.put('a', 'a', 6); cache.put('b', 'b', 6)
        assert cache.get('a') is None and cache.bytes == 6
        cache.put('large', 'large', 11)
        assert len(cache.entries) == 1
    assert content_cache('source') is None
    assert not scope['source'].entries


def test_closure_rechecks_bytes_inventory_and_returns_copy(tmp_path):
    src=tmp_path/'src';src.mkdir()
    main=src/'main.py';a=src/'a.py';b=src/'b.py'
    main.write_text('import a\n');a.write_text('pass\n');b.write_text('pass\n')
    with collection_reuse():
        first=_import_closure(tmp_path,{main});first.clear()
        assert _import_closure(tmp_path,{main}) == {main,a}
        stat=main.stat();main.write_text('import b\n');os.utime(main,ns=(stat.st_atime_ns,stat.st_mtime_ns))
        assert _import_closure(tmp_path,{main}) == {main,b}
        b.unlink()
        assert _import_closure(tmp_path,{main}) == {main}


def test_account_alias_copy_and_corruption_with_restored_stat(tmp_path):
    store=RunStore(tmp_path)
    identity={'NI':'fixture'}
    store.save_account('one',{'daily':pd.DataFrame({'nav':[1.,2.], 'nested':[[1,2],[3,4]]})},identity,{'status':'passed'})
    with collection_reuse():
        a, _=store.load_account('one',identity,required=True)
        a['daily'].loc[0,'nav']=99
        if a['daily'].iloc[0]['nested'].flags.writeable:
            a['daily'].iloc[0]['nested'][0]=99
        b, _=store.load_account('one',identity,required=True)
        assert b['daily'].nav.tolist() == [1.,2.]
        assert b['daily'].iloc[0]['nested'][0] == 1
        path=tmp_path/'accounts/one/daily.parquet';stat=path.stat();raw=path.read_bytes()
        path.write_bytes(raw[:-1]+bytes([raw[-1]^1]));os.utime(path,ns=(stat.st_atime_ns,stat.st_mtime_ns))
        with pytest.raises(Exception,match='corrupted'):
            store.load_account('one',identity,required=True)


def test_fire_arrays_immutable_metadata_isolated_and_content_changes(tmp_path):
    write_json(tmp_path/'market.json',{'calendar':['2020-01-02'],'codes':['A'],'stocks':[], 'actions':[], 'action_issues':[], 'suspensions':[], 'delisted':{},'pauses':{}})
    np.savez_compressed(tmp_path/'quotes.npz',close=np.array([[1.]]))
    write_json(tmp_path/'manifest.json',{'entries':{name:{'file':name,'sha256':file_hash(tmp_path/name)} for name in ('market.json','quotes.npz')}})
    snapshot=Snapshot(tmp_path)
    with collection_reuse():
        a=load_fire_market(snapshot);b=load_fire_market(snapshot)
        assert np.shares_memory(a.arrays['close'],b.arrays['close'])
        with pytest.raises(ValueError): a.arrays['close'].setflags(write=True)
        a.codes.append('B');a.actions.append({'x':1});a.arrays.clear()
        assert b.codes == ['A'] and b.actions == []
        np.savez_compressed(tmp_path/'quotes.npz',close=np.array([[2.]]))
        assert load_fire_market(snapshot).arrays['close'][0,0] == 2
        with pytest.raises(Exception,match='hash mismatch'): Snapshot(tmp_path)


def test_market_cache_preserves_utf8_only_reader(tmp_path):
    from types import SimpleNamespace
    # json.loads(bytes) would silently accept UTF-16, unlike the original reader.
    (tmp_path/'market.json').write_bytes('{"calendar": []}'.encode('utf-16'))
    np.savez_compressed(tmp_path/'quotes.npz', close=np.zeros((0, 0)))
    snapshot = SimpleNamespace(root=tmp_path, identity='utf16-fixture')
    with pytest.raises(UnicodeDecodeError):
        load_fire_market(snapshot)
    with collection_reuse(), pytest.raises(UnicodeDecodeError):
        load_fire_market(snapshot)



@pytest.mark.parametrize('order', ['C', 'F'])
@pytest.mark.parametrize('dtype', ['float64', '>f8'])
def test_market_preserves_npy_layout_dtype_bits_and_reductions(tmp_path, order, dtype):
    values=np.array([[1e16,1,1,1,1,1,1,-1e16]]*2+
                    [[-0.,0.,np.nan,np.inf,1,1,1,1]],dtype=dtype,order=order)
    write_json(tmp_path/'market.json',{'calendar':['2020-01-02','2020-01-03','2020-01-06'],
        'codes':[str(i) for i in range(8)],'stocks':[], 'actions':[],
        'action_issues':[{'nested':['original']}], 'suspensions':[], 'delisted':{},'pauses':{}})
    np.savez_compressed(tmp_path/'quotes.npz',close=values)
    write_json(tmp_path/'manifest.json',{'entries':{name:{'file':name,'sha256':file_hash(tmp_path/name)}
        for name in ('market.json','quotes.npz')}})
    snapshot=Snapshot(tmp_path);original=load_fire_market(snapshot)
    expected=original.arrays['close']
    with collection_reuse():
        first=load_fire_market(snapshot)
        first.action_issues[0]['nested'].append('mutated')
        for actual in (first,load_fire_market(snapshot)):
            current=actual.arrays['close']
            assert current.dtype==expected.dtype and current.shape==expected.shape
            assert current.strides==expected.strides
            assert current.tobytes(order='A')==expected.tobytes(order='A')
            assert not current.flags.writeable
            with pytest.raises(ValueError):current.setflags(write=True)
            np.testing.assert_array_equal(current.sum(axis=1),expected.sum(axis=1),strict=True)
        assert load_fire_market(snapshot).action_issues==original.action_issues


def test_empty_npz_preserves_original_loader_behavior(tmp_path):
    from types import SimpleNamespace
    write_json(tmp_path/'market.json',{'calendar':['2020-01-02'],'codes':['A'],'stocks':[],
        'actions':[], 'action_issues':[], 'suspensions':[], 'delisted':{},'pauses':{}})
    np.savez_compressed(tmp_path/'quotes.npz')
    snapshot=SimpleNamespace(root=tmp_path,identity='empty-npz')
    original=load_fire_market(snapshot)
    with collection_reuse():
        for _ in range(2):
            cached=load_fire_market(snapshot)
            assert cached.arrays==original.arrays=={}
            assert cached.calendar.equals(original.calendar) and cached.codes==original.codes
