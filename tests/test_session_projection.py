from datetime import datetime
from pathlib import Path
from types import SimpleNamespace
import numpy as np
import pandas as pd
import pytest

from quant_research.adapters.storage import read_json, write_json
from quant_research.continuity import session
from quant_research.core.experiment import canonical_hash
from test_research_session import ArchiveFixture


def test_compact_projection_preserves_typed_values_and_unicode(tmp_path):
    value={'研究':np.array([np.float64(1.25),np.nan]),'flag':np.bool_(True),
           'count':np.int64(7),'missing':[pd.NA,pd.NaT,float('inf')],
           'date':datetime(2026,10,7,12,30),'path':Path('a/b'),'zero':-0.0}
    # Retain the existing writer's NaT string representation; this change only
    # alters whitespace, including for this legacy datetime-like sentinel.
    expected={'研究':[1.25,None],'flag':True,'count':7,'missing':[None,'NaT',None],
              'date':'2026-10-07 12:30:00','path':str(Path('a/b')),'zero':-0.0}
    pretty,compact=tmp_path/'evidence.json',tmp_path/'projection.json'
    write_json(pretty,value)
    write_json(compact,value,compact=True)
    assert read_json(pretty)==read_json(compact)==expected
    assert '研究' in compact.read_text('utf-8')
    assert '\n' not in compact.read_text('utf-8')
    assert '\n' in pretty.read_text('utf-8')
    assert canonical_hash(read_json(pretty))==canonical_hash(read_json(compact))
    assert compact.stat().st_size<pretty.stat().st_size


def test_compact_write_failure_preserves_previous_projection(tmp_path):
    path=tmp_path/'session.json'
    write_json(path,{'revision':'original'},compact=True)
    prior=path.read_bytes()
    with pytest.raises(TypeError):
        write_json(path,{'unsupported':object()},compact=True)
    assert path.read_bytes()==prior


def test_session_projection_keeps_central_body_revision_and_authority(tmp_path):
    store=ArchiveFixture(tmp_path/'archive')
    ledger=SimpleNamespace(workspace=tmp_path,store=store)
    body={'lane':'trend_following','run_id':'projection','status':'active',
          'started_at':'2026-10-07T04:00:00+00:00','history_ref':None,
          'comparisons':[{'candidate':'原策略','net_return':-0.125}]}
    path=tmp_path/'session.json'
    revision=session._save(ledger,body,path)
    assert store.get('research_session','trend_following/projection')==(body,canonical_hash(body))
    assert read_json(path)=={'record':body,'revision':revision}
    assert '\n' not in path.read_text('utf-8')
    # A changed local projection cannot override the verified central record.
    local=read_json(path)
    local['record']['comparisons'][0]['net_return']=999.
    write_json(path,local,compact=True)
    restored,_,verified=session.load_session(ledger,path,state={'lane':'trend_following'})
    assert restored==body and verified==revision
