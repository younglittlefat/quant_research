"""A lane-neutral batch of campaigns over (candidate, cohort) units (execution skeleton 3b-2, 3b-4).

The batch entry of a lane loads its plan and task, then calls these stages with a binding:

1. ``settle``: a registered cohort whose saved result is complete is delivered once; the rest
   are pending, in matrix order.
2. ``pooled_receipts`` (only for a pooled evidence gate): every cohort of a candidate is counted
   from its targets, and the count is frozen as the candidate's gate receipt before any account.
   A candidate whose pooled count falls short runs no campaign.
3. ``dispatch``: each pending cohort runs one campaign: release check, frozen request, account
   workers, preparation, campaign, then the resource budget check.

The binding supplies only what is lane-specific:

    verify()                     release check before every delivery and every cohort
    check_registered(key, spec)  a registered attempt still has the requested definition
    completed(spec)              its saved result and accounts are complete and unchanged
    reference(path)              the lane's evidence reference
    classification(key, spec)    the frozen feasibility classification of a completed attempt
    root(key, spec)              the cohort's campaign root
    unit(key)                    (frozen request record, account worker prepare spec)
    prepare(key, store)          (campaign adapter, feasibility card or None)
    options(key, spec)           further run_campaign options (account cache, recovery)
    gate_count(key)              for a pooled gate: {'window', 'count'} or {'window', 'gap'}
    receipt_root(item)           for a pooled gate: where the candidate's receipt is frozen

Nothing here writes central state except the delivery registration of completed attempts.
"""
import gc
from pathlib import Path

from .contracts import require
from ..adapters.storage import RunStore, file_hash
from ..core.evaluation import pooled_gate_receipt


def settle(ledger, body, matrix, binding, *, dry_run=False):
    """Deliver completed registered attempts once; return (pending keys, registered count)."""
    from . import session
    pending, registered = [], 0
    delivered = {row['item_id']: row for row in body.get('deliveries', [])}
    for key, spec in matrix.items():
        if spec is not None:
            binding.check_registered(key, spec)
        if not binding.completed(spec):
            pending.append(key)
            continue
        prior = delivered.get(spec['comparison_id'])
        if prior is not None:
            require(prior['status'] == 'completed' and
                    prior['result_ref']['sha256'] == file_hash(spec['result_path']),
                    'registered campaign delivery differs from saved result')
            continue
        require(body['status'] == 'active', 'closed task lacks its campaign delivery')
        if dry_run:
            registered += 1  # would register; a dry run writes nothing central
            continue
        binding.verify()
        session.record_delivery(ledger, item_id=spec['comparison_id'], comparison_id=spec['comparison_id'],
                                classification=binding.classification(key, spec), status='completed',
                                result_ref=binding.reference(spec['result_path']))
        registered += 1
    return pending, registered


def pooled_receipts(keys, binding, rule):
    """Stage 2 of a pooled gate: per candidate, the count of every cohort of the batch selection
    (completed ones too, so a resumed batch refreezes the same receipt), before any account.

    Returns {item: {'ref', 'receipt'}}. Gap cohorts stay in the receipt as recorded gaps."""
    by_item = {}
    for item, cohort in keys:
        by_item.setdefault(item, []).append(cohort)
    receipts = {}
    for item, names in by_item.items():
        counts = {cohort: binding.gate_count((item, cohort)) for cohort in names}
        receipt = pooled_gate_receipt(item, rule, counts)
        store = RunStore(Path(binding.receipt_root(item)))
        store.freeze('gate-receipt.json', receipt)
        path = store.root/'gate-receipt.json'
        receipts[item] = {'ref': {'path': str(path.resolve()), 'sha256': file_hash(path), 'bytes': path.stat().st_size},
                          'receipt': receipt}
    return receipts


def dispatch(pending, matrix, binding, *, processes, observe, budget_bytes, workers, campaign, receipts=None,
             reuse_worker=False):
    """Stage 3: one campaign per pending cohort, in order; returns the process observation.

    ``workers(count, spec)`` starts account workers that prepare while this process does;
    ``campaign`` is ``runner.run_campaign``. With ``receipts`` (a pooled gate) a candidate that
    did not pass runs nothing and a recorded gap cohort is skipped; every other campaign checks
    its own recount against its candidate's receipt."""
    receipts = receipts or {}
    persistent = None
    try:
      with observe() as measured:
        for key in pending:
            item, cohort = key
            gate = receipts.get(item)
            if gate is not None and (not gate['receipt']['pooled']['passed'] or 'gap' in gate['receipt']['cohorts'][cohort]):
                continue  # nothing of a stopped candidate runs; a recorded gap has no campaign
            binding.verify()
            spec = matrix.get(key)
            root = Path(binding.root(key, spec))
            frozen, worker_spec = binding.unit(key)
            store = RunStore(root)
            store.freeze('request.json', frozen)
            options = dict(binding.options(key, spec))
            options['account_processes'] = processes
            if gate is not None:
                options['gate_receipt'] = {'ref': gate['ref'], 'cohort': cohort}
            # Independent accounts of one cohort replay in the frozen number of processes; the
            # worker starts first and prepares while this process does. Central delivery stays
            # serial in this process. Recovery keeps its serial path.
            started = None
            if not options.get('execution_recovery_ref') and processes > 1:
                if reuse_worker:
                    require(processes == 2, 'cohort worker reuse supports one child only')
                    if persistent is None:
                        persistent = workers(processes, worker_spec)
                    else:
                        persistent.reset(worker_spec)
                    started = persistent
                else:
                    started = workers(processes, worker_spec)
            adapter = None
            try:
                adapter, card = binding.prepare(key, store)
                campaign(adapter, root, **({'feasibility': {item: card}} if card is not None else {}), **options,
                         **({'account_workers': started} if started is not None else {}))
            finally:
                if started is not None and started is not persistent:
                    started.close()
            require(not measured['observation_errors'] and measured['peak_process_tree_rss_bytes'] <= budget_bytes,
                    'batch process tree exceeded frozen resource budget')
            del adapter
            gc.collect()
    finally:
        if persistent is not None:
            persistent.close()
    return measured


def receipt_decisions(receipts):
    """Per candidate: the pooled decision and the gap cohorts, for the batch summary."""
    return {item: {'passed': row['receipt']['pooled']['passed'], 'total': row['receipt']['pooled']['total'],
                   'minimum': row['receipt']['pooled']['minimum'], 'gaps': row['receipt']['pooled']['gaps'],
                   'receipt_ref': row['ref']}
            for item, row in receipts.items()}
