"""Bounded public document requests with one durable receipt per attempt."""
from hashlib import sha256
from pathlib import Path
import time
from urllib.parse import urlsplit, urlunsplit
from urllib.request import urlopen
import re

from .storage import RunStore, file_hash, read_json, write_json
from ..core.experiment import EvidenceError, canonical_hash


def _require(ok, message):
    if not ok: raise EvidenceError('source', message)


def public_url(url):
    parts = urlsplit(url)
    _require(parts.scheme in ['http', 'https'] and parts.netloc and not parts.username and not parts.password,
             'public source requires HTTP(S) without embedded credentials')
    return urlunsplit((parts.scheme, parts.netloc, parts.path, '', ''))


def fetch_document(url, *, timeout, max_bytes):
    with urlopen(url, timeout=timeout) as response:
        data = response.read(max_bytes+1)
        _require(len(data) <= max_bytes, 'source exceeds response byte limit')
        return response.status, response.headers.get('Content-Type', ''), data


def collect_sources(requests, root, *, max_calls, max_seconds, max_bytes, fetch=fetch_document):
    root = Path(root); store = RunStore(root)
    _require(type(max_calls) is int and max_calls >= 0 and max_seconds > 0 and max_bytes >= 0, 'invalid source budget')
    specs = []
    for request in requests:
        _require(re.fullmatch('[A-Za-z0-9_-]{1,80}', request['id']) is not None, 'unsafe source id')
        _require(request['expected'] in ['pdf', 'html'], 'unsupported document type')
        specs.append({'id': request['id'], 'url': public_url(request['url']),
                      'url_sha256': sha256(request['url'].encode()).hexdigest(), 'expected': request['expected']})
    _require(len({s['id'] for s in specs}) == len(specs), 'duplicate source id')
    store.freeze('source-plan.json', {'requests': specs, 'max_calls': max_calls,
        'max_seconds': max_seconds, 'max_bytes': max_bytes})
    journal = root/'source-receipts.json'
    receipts = read_json(journal) if journal.exists() else []
    start = time.monotonic(); prior_seconds = sum(r['seconds'] for r in receipts)
    consumed_bytes = sum(r.get('bytes', 0) for r in receipts)
    successful = {r['id']:r for r in receipts if r['status'] == 'received'}
    for spec, request in zip(specs, requests):
        if spec['id'] in successful:
            row = successful[spec['id']]
            _require(file_hash(root/row['file']) == row['sha256'], 'verified source cache changed')
            continue
        remaining = max_seconds - prior_seconds - (time.monotonic()-start)
        if len(receipts) >= max_calls or remaining <= 0 or consumed_bytes >= max_bytes: break
        row = {**spec, 'attempt':len(receipts)+1, 'status':'unavailable'}; begin = time.monotonic()
        try:
            status, content_type, body = fetch(request['url'], timeout=min(20., remaining), max_bytes=max_bytes-consumed_bytes)
            row['http_status'] = status
            _require(isinstance(body, bytes) and len(body) <= max_bytes-consumed_bytes, 'source exceeds response byte limit')
            row['bytes'] = len(body); consumed_bytes += len(body)
            _require(200 <= status < 300, 'source HTTP status is not successful')
            if spec['expected'] == 'pdf':
                _require(body.startswith(b'%PDF-') and b'%%EOF' in body[-2048:], 'response is not a complete PDF')
            else:
                _require('html' in content_type.lower() and (b'<html' in body[:4096].lower() or b'<!doctype html' in body[:4096].lower()), 'response is not HTML')
            path = root/(spec['id']+'.'+spec['expected'])
            _require(not path.exists(), 'source output already exists without a verified receipt')
            path.write_bytes(body)
            row.update(status='received', sha256=file_hash(path), file=path.name)
        except Exception as exc:
            # Exceptions can contain URLs, headers or credentials. Their class
            # and HTTP code suffice to classify a failed request safely.
            row['error_type'] = type(exc).__name__
            if getattr(exc, 'code', None): row['http_status'] = exc.code
        row['seconds'] = time.monotonic()-begin
        receipts.append(row); write_json(journal, receipts)
    return {'requests': receipts, 'calls': len(receipts),
            'seconds': prior_seconds+time.monotonic()-start,
            'pending': [s['id'] for s in specs if not any(r['id']==s['id'] and r['status']=='received' for r in receipts)]}
