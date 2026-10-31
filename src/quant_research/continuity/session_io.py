"""Bounded parallel reads of immutable session workloads; no session writes."""
from concurrent.futures import ThreadPoolExecutor
from contextvars import ContextVar
from quant_research.adapters.central import CentralStore as _CentralStore


reader_factory_override = ContextVar('session_inventory_reader_factory',default=None)


class ReadCatalog(_CentralStore):
    def _open_connection(self):
        connection=super()._open_connection()
        try:
            with connection.cursor() as cursor:
                cursor.execute('SET SESSION TRANSACTION READ ONLY')
        except BaseException:
            connection.close()
            raise
        return connection


def parallel_inventory(specs, workspace, inventory, verified_context):
    """Retain original result/error order and one read connection per chunk.

    Each workload still invokes the original inventory verifier. Independent
    chunks own read-evidence contexts and share only immutable verified entries;
    no authoritative store, CAS mutation or account execution runs in a thread.
    """
    from quant_research.adapters.central import read_evidence_operation,_evidence_read_store,_EVIDENCE_READ
    verified = verified_context.get()
    parent = _evidence_read_store()
    factory = reader_factory_override.get() or getattr(parent,'inventory_read_factory',None)
    if factory is None:
        factory = lambda:ReadCatalog(prefix=parent.prefix,connect=parent._connect,archive_root=parent.archive_root)

    def chunk(indexed):
        token = verified_context.set(verified)
        values = []
        try:
            with read_evidence_operation():
                reader=factory()
                state=_EVIDENCE_READ.get()
                state['stack'].enter_context(reader.batch_connections())
                state['store']=reader
                for index, spec in indexed:
                    try:
                        value = inventory(spec, workspace)
                    except Exception as error:
                        values.append((index, None, error))
                    else:
                        values.append((index, value, None))
        finally:
            verified_context.reset(token)
        return values,reader.measurements['connections']

    indexed = list(enumerate(specs))
    results = [None]*len(indexed)
    if len(indexed) < 32:
        groups = [chunk(indexed)]
    else:
        with ThreadPoolExecutor(max_workers=4, thread_name_prefix='workload-read') as executor:
            groups = list(executor.map(chunk, (indexed[offset::4] for offset in range(4))))
    connections=0
    for group,count in groups:
        connections+=count
        for index, value, error in group:
            results[index] = (value, error)
    parent.measurements['readonly_inventory_connections']=parent.measurements.get('readonly_inventory_connections',0)+connections
    for value, error in results:
        if error is not None:
            raise error
        yield value
