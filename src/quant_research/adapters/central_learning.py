"""LearningJournal validation with a shared transactional event stream."""
from contextlib import contextmanager
import json
from .learning import LearningJournal
from .central import CentralStore, check
from ..core.experiment import canonical_hash


class CentralLearningJournal(LearningJournal):
    def __init__(self, name, *, evidence_root='.', store=None):
        super().__init__('.',evidence_root=evidence_root)
        self.store = store or CentralStore()
        self.key = 'learning:'+name
        self.cursor = None

    def resolve(self, ref):
        local=self.evidence_root/ref['path']
        if local.is_file():
            from .storage import file_hash
            check(file_hash(local)==ref['sha256'],'local evidence missing or changed')
            return local
        return self.store.resolve(ref['sha256'])

    @contextmanager
    def writer(self):
        with self.store.stream(self.key) as c:
            self.cursor = c
            try: yield
            finally: self.cursor = None

    def events(self):
        if self.cursor is None:
            with self.store.connection() as con, con.cursor() as c:
                rows = list(self.store.stream_rows(c,self.key))
        else: rows = self.store.stream_rows(self.cursor,self.key)
        result = []
        for seq,body,digest in rows:
            event = json.loads(body)
            check(seq == len(result)+1 and digest == event['sha256'], 'learning event sequence differs')
            check(canonical_hash({k:v for k,v in event.items() if k!='sha256'}) == digest and
                  event['previous'] == (result[-1]['sha256'] if result else None), 'learning chain changed')
            result.append(event)
        return result

    def persist(self, event):
        check(self.cursor is not None, 'learning writer transaction required')
        self.store.append_event(self.cursor,self.key,len(self.events())+1,json.dumps(event,ensure_ascii=False),event['sha256'])

    def append(self, operation, payload):
        for ref in payload.get('evidence_refs',[]):
            item = self.store.stage_object(self.resolve(ref),ref['sha256'])
            item['sources'] = ['quant-research:'+ref['path']]
            self.store.register_objects([item])
        return super().append(operation,payload)

    def import_events(self, rows):
        # Preserve original event bytes/identities while making their evidence portable.
        for event in rows:
            for ref in event['payload'].get('evidence_refs',[]):
                item=self.store.stage_object(self.resolve(ref),ref['sha256'])
                self.store.register_objects([item])
        with self.writer():
            existing = self.events()
            check(rows[:len(existing)] == existing, 'learning import differs from existing history')
            for event in rows[len(existing):]:
                check(event['previous'] == (existing[-1]['sha256'] if existing else None) and
                      canonical_hash({k:v for k,v in event.items() if k!='sha256'}) == event['sha256'], 'import chain invalid')
                self.persist(event); existing.append(event)
        return self.status()
