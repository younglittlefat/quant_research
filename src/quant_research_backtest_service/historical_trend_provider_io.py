"""Bound read-only input checks for one frozen Trend provider."""

from concurrent.futures import ThreadPoolExecutor

from quant_research.adapters.central import ordered_evidence_reads, resolve_evidence
from quant_research.continuity.contracts import require, required, verify_provider

from .historical_replay_catalog import current_read_only_catalog


def _checked_ref(ref, workspace, archive_resolver):
    required(ref, ['path', 'sha256'])
    return resolve_evidence(ref, workspace, archive_resolver=archive_resolver)


def verify_trend_provider(provider, workspace):
    """Run the original provider contract with independently scheduled byte checks."""
    catalog = current_read_only_catalog()
    if catalog is None or type(provider) is not dict or type(provider.get('dependencies')) is not list:
        return verify_provider(provider, workspace)

    with ThreadPoolExecutor(max_workers=4) as pool:
        ordered = None

        def verify_in_order(ref, requested_workspace):
            nonlocal ordered
            if ordered is None:
                # The original contract has validated the provider structure and callable by this point.
                refs = [provider['entrypoint'], *provider['dependencies']]
                ordered = iter([(item, pool.submit(_checked_ref, item, workspace, catalog.resolve)) for item in refs])
            expected, result = next(ordered)
            require(ref is expected and requested_workspace == workspace, 'frozen Trend provider verification order changed')
            return result.result()

        with ordered_evidence_reads(verify_in_order):
            verify_provider(provider, workspace)
        require(ordered is not None and next(ordered, None) is None, 'frozen Trend provider verification inventory changed')
