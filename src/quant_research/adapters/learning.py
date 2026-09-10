"""Append-only prediction/observation journal. It never promotes a strategy."""
from datetime import datetime, timezone
from contextlib import contextmanager
import json
import math
import os
from pathlib import Path

from .storage import file_hash, read_json
from ..core.experiment import EvidenceError, canonical_hash


def verify_refs(refs, *, root=Path('.')):
    if not refs:
        raise EvidenceError('learning', 'hashed evidence references are required')
    for ref in refs:
        from .central import resolve_evidence
        resolve_evidence(ref,root)


class LearningJournal:
    def __init__(self, root, *, evidence_root=Path('.')):
        self.root = Path(root)
        self.evidence_root = Path(evidence_root)

    def resolve(self, ref):
        from .central import resolve_evidence
        return resolve_evidence(ref,self.evidence_root)

    def verify(self, refs):
        if not refs: raise EvidenceError('learning','hashed evidence references are required')
        for ref in refs:self.resolve(ref)

    def events(self):
        path = self.root/'events.jsonl'
        rows = []
        if not path.exists():return rows
        for line in path.read_text(encoding='utf-8').splitlines():
            row = json.loads(line)
            payload = {k:v for k,v in row.items() if k != 'sha256'}
            if row['sha256'] != canonical_hash(payload) or row['previous'] != (rows[-1]['sha256'] if rows else None):
                raise EvidenceError('learning', 'journal chain changed')
            rows.append(row)
        return rows

    @contextmanager
    def writer(self):
        self.root.mkdir(parents=True, exist_ok=True)
        lock = self.root/'writer.lock'
        try:
            handle = lock.open('x', encoding='utf-8')
        except FileExistsError as exc:
            raise EvidenceError('learning', 'another journal writer is active') from exc
        try:
            with handle:
                yield
        finally:
            lock.unlink(missing_ok=True)

    def persist(self, event):
        with (self.root/'events.jsonl').open('a', encoding='utf-8', newline='\n') as stream:
            stream.write(json.dumps(event,ensure_ascii=False,sort_keys=True,allow_nan=False)+'\n')
            stream.flush();os.fsync(stream.fileno())

    def append(self, operation, payload):
        with self.writer():
            rows = self.events()
            registrations = {r['payload']['claim_id']:r for r in rows if r['operation']=='register'}
            claim_id = payload['claim_id']
            if operation == 'register':
                if claim_id in registrations:raise EvidenceError('learning','claim already registered; use a new revision')
                for key in ['prediction','falsifier','scope','dependencies','criteria','evidence_refs']:
                    if not payload.get(key):raise EvidenceError('learning','incomplete prediction', field=key)
                criteria = payload['criteria']
                if len({c['metric'] for c in criteria}) != len(criteria):raise EvidenceError('learning','duplicate metric')
                for c in criteria:
                    if c['operator'] not in ['>=','<=','=='] or not isinstance(c['threshold'],(int,float)) or not math.isfinite(c['threshold']):
                        raise EvidenceError('learning','invalid criterion')
                self.verify(payload['evidence_refs'])
                if payload.get('supersedes'):
                    if payload['supersedes'] not in registrations or not payload.get('revision_reason'):
                        raise EvidenceError('learning','revision needs an existing claim and reason')
            elif operation == 'evaluate':
                if claim_id not in registrations:raise EvidenceError('learning','prediction must precede validation')
                self.verify(payload['evidence_refs'])
                registered = registrations[claim_id]
                metrics = {}
                for metric, binding in payload['bindings'].items():
                    evidence = read_json(self.resolve(payload['evidence_refs'][binding['evidence']]))
                    observed = datetime.fromisoformat(evidence['observed_at'])
                    if observed < datetime.fromisoformat(registered['at']) or observed > datetime.now(timezone.utc):
                        raise EvidenceError('learning','observation must follow registration and cannot be future-dated')
                    value = evidence
                    for part in binding['path'].split('.'):value = value[part]
                    if not isinstance(value,(float,int)) or not math.isfinite(value):
                        raise EvidenceError('learning','metric must be finite',metric=metric)
                    metrics[metric] = value
                checks = []
                for criterion in registered['payload']['criteria']:
                    key, op, threshold = (criterion[k] for k in ['metric','operator','threshold'])
                    value = metrics.get(key)
                    passed = None if value is None else {'>=':lambda:value>=threshold,'<=':lambda:value<=threshold,'==':lambda:value==threshold}[op]()
                    checks.append({**criterion,'observed':value,'passed':passed})
                status = 'refuted' if any(c['passed'] is False for c in checks) else ('inconclusive' if any(c['passed'] is None for c in checks) else 'supported')
                payload = {**payload,'metrics':metrics,'checks':checks,'status':status,'registration_sha256':registered['sha256']}
            else:raise EvidenceError('learning','unknown operation')
            event = {'operation':operation,'payload':payload,'at':datetime.now(timezone.utc).isoformat(),
                     'previous':rows[-1]['sha256'] if rows else None}
            event['sha256'] = canonical_hash(event)
            self.persist(event)
            return event

    def status(self, *, verify_evidence=True):
        result = {}
        for event in self.events():
            payload = event['payload'];key = payload['claim_id']
            if verify_evidence:self.verify(payload['evidence_refs'])
            if event['operation']=='register':
                result[key]={'claim_id':key,'prediction':payload['prediction'],'scope':payload['scope'],
                             'status':'pending','registration_sha256':event['sha256'],'supersedes':payload.get('supersedes')}
            else:result[key].update(status=payload['status'],checks=payload['checks'],validation_sha256=event['sha256'])
        return list(result.values())
