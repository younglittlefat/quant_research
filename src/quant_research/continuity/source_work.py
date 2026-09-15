"""Run a registered source-only diagnostic with the common publication path."""
from pathlib import Path
import time

from .contracts import require
from .publication import diagnostic_finish
from ..adapters.source_requests import collect_sources
from ..adapters.storage import file_hash, write_json, RunStore, timing_context


def run_source_check(ledger, trial_id, *, owner='agent'):
    state=ledger.status()['state']; trial=state['trials'][trial_id]
    require(trial.get('stage') == 'source_check' and trial['kind'] == 'diagnostic', 'source runner needs a source-check plan')
    require(trial.get('source_requests'), 'source requests must be frozen in the plan')
    token=ledger.claim(trial_id,owner=owner)['token']
    root=ledger.path.parent/'runs'/trial_id/token; start=time.monotonic()
    try:
        with RunStore(root).timed('source_requests', lane=state['lane'], run_id=timing_context().get('run_id', trial_id),
                                  trial_id=trial_id, parent_mechanism=trial['direction_id']) as counters:
            finding=collect_sources(trial['source_requests'],root,max_calls=trial['resources']['data_calls'],
                max_seconds=trial['resources']['seconds'],max_bytes=max(0,trial['resources']['storage_bytes']-65536))
            counters.update(requests=finding['calls'], pending=len(finding['pending']))
        path=root/'source-result.json';write_json(path,finding)
        ref={'path':str(path.resolve()),'sha256':file_hash(path)}
        refs=[ref,{'path':str((root/'source-receipts.json').resolve()),'sha256':file_hash(root/'source-receipts.json')}] if (root/'source-receipts.json').exists() else [ref]
        for row in finding['requests']:
            if row['status']=='received':refs.append({'path':str((root/row['file']).resolve()),'sha256':row['sha256']})
        reflection={'observed':'Per-source results recorded', 'explanation':'Missing sources block dependent replay' if finding['pending'] else 'Requested documents received; content does not by itself certify historical timing',
            'next_action':'inspect original evidence before dependent replay','memory_application':trial['memory_application'],
            'failure_boundary':'These exact requests and their frozen budget'}
        if finding['pending']:
            ledger.fail(token,kind='data',reason='source requests incomplete; successful documents retained')
            ledger.reflect({'trial_id':trial_id,**reflection,'learning_refs':refs})
        else:
            diagnostic_finish(ledger,token,root,outcome={'finding':finding,'evidence_refs':refs},
                usage={'seconds':time.monotonic()-start,'data_calls':finding['calls'],
                       'storage_bytes':sum(p.stat().st_size for p in root.iterdir() if p.is_file())},reflection=reflection)
        return ledger.handoff(compact=True)
    except Exception:
        current=ledger.status()['state']
        if current['lease'] and current['lease']['token']==token:
            ledger.fail(token,kind='implementation',reason='source worker failed; inspect durable per-request receipts')
        raise
