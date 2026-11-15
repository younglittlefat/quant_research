"""The existing state machine backed by a globally scoped MySQL stream."""
from contextlib import contextmanager
from pathlib import Path

from .ledger import ResearchLedger
from .contracts import require
from ..adapters.central import CentralStore, check


class MySQLResearchLedger(ResearchLedger):
    def __init__(self, lane, *, workspace='.', store=None, fixture_id=None):
        from ..lanes.adapters import REGISTRY
        check(lane in REGISTRY, 'unknown lane')
        self.central_lane = lane
        self.store = store or CentralStore()
        self.fixture_id = fixture_id
        self.stream_key = 'fixture:'+fixture_id if fixture_id else 'lane:'+lane
        # Only execution scratch uses a workspace path; event authority never does.
        super().__init__(Path(workspace)/'artifacts'/'continuous-research'/lane/'central',workspace=workspace)

    @contextmanager
    def _transaction(self):
        with self.store.stream(self.stream_key) as c:
            yield c

    def _rows(self, c):
        return self.store.stream_rows(c,self.stream_key)

    def _row_signatures(self, c):
        return self.store.stream_row_signatures(c,self.stream_key)

    def _insert(self, c, seq, body, digest):
        self.store.append_event(c,self.stream_key,seq,body,digest)

    def _memory(self):
        return self.store.get('memory','published')[0]

    def create(self, mandate):
        require(mandate['lane'] == self.central_lane, 'lane identity differs')
        require((mandate['purpose']=='engineering_fixture') == bool(self.fixture_id), 'fixture and real streams must be separate')
        return super().create(mandate)

    def _save(self, con, state, operation, payload, previous, seq, before=None, *, changes=None):
        # Persist referenced bytes before the transaction publishes their identities.
        seen = set()
        def visit(value):
            if isinstance(value,dict):
                if isinstance(value.get('path'),str) and isinstance(value.get('sha256'),str):
                    digest = value['sha256']
                    if digest not in seen:
                        seen.add(digest)
                        con.execute(f'SELECT sha256 FROM {self.store.prefix}object WHERE sha256=%s',(digest,))
                        if con.fetchone() is None:
                            from .contracts import verify_ref
                            obj = self.store.stage_object(verify_ref(value,self.workspace),digest)
                            self.store.register_objects([obj])
                for child in value.values(): visit(child)
            elif isinstance(value,list):
                for child in value: visit(child)
        visit(state)
        return super()._save(con,state,operation,payload,previous,seq,before,changes=changes)

    def direction(self, payload):
        # Failure to query old history stops a real direction before it is registered.
        history = self.store.legacy_search(query=payload['memory_query'],lane=self.central_lane,limit=8)
        return super().direction({**payload,'legacy_history':history})
