"""Point-in-time reads of reference data and their provenance limitations."""
import pandas as pd

from .experiment import EvidenceError


def asof(table, decision_ts, *, key_cols=('ts_code',), valid_from='valid_from',
         valid_to='valid_to', known_at='known_at', vintage_id='vintage_id',
         source_ref='source_ref', allow_assumed_known_at=None, strict_ambiguity=True):
    """Return (active rows, limitations). Both validity boundaries are inclusive."""
    keys = [key_cols] if isinstance(key_cols, str) else list(key_cols)
    cutoff = pd.Timestamp(decision_ts)
    if cutoff.tz is None:
        cutoff = cutoff.tz_localize('Asia/Shanghai')

    def times(column):
        raw = table[column]
        values = pd.to_datetime(raw.astype('string') if pd.api.types.is_numeric_dtype(raw) else raw, format='mixed')
        if values.dt.tz is None:
            values = values.dt.tz_localize(cutoff.tz)
        return values

    active = times(valid_from).le(cutoff)
    if valid_to in table:
        end = times(valid_to)
        active &= end.isna() | end.ge(cutoff)
    published = times(known_at) if known_at in table else None
    missing = published.isna() if published is not None else pd.Series(True, index=table.index)
    if (known_at not in table or missing.any()) and not (
            isinstance(allow_assumed_known_at, str) and allow_assumed_known_at.strip()):
        raise EvidenceError('timing', 'missing_known_at', field=known_at)
    if known_at in table:
        active &= missing | published.le(cutoff)
    limitations = []
    assumed = table.loc[active & missing].reindex(columns=[vintage_id, source_ref])
    for vintage, source in assumed.itertuples(index=False, name=None):
        limitation = {'status': 'assumed_known_at', 'reason': allow_assumed_known_at,
                      'vintage_id': None if pd.isna(vintage) else vintage,
                      'source_ref': None if pd.isna(source) else source}
        if limitation not in limitations:
            limitations.append(limitation)
    rows = table.loc[active]
    metadata = {valid_from, valid_to, known_at, vintage_id, source_ref}
    facts = rows[[c for c in rows if c not in metadata or c in keys]].drop_duplicates()
    duplicates = facts.duplicated(keys, keep=False)
    if strict_ambiguity and duplicates.any():
        raise EvidenceError('source', 'ambiguous_asof_record', decision_ts=str(cutoff),
                            keys=facts.loc[duplicates, keys].drop_duplicates().to_dict('records'))
    return rows, limitations


def declared_universe_metadata(name, selection_date, *, full_contemporaneous_coverage=False):
    selected = pd.Timestamp(selection_date)
    if pd.isna(selected):
        raise EvidenceError('timing', 'missing_universe_selection_date', universe=name)
    return {'declared_universe': name, 'selection_date': selected.date().isoformat(),
            'tags': [] if full_contemporaneous_coverage else ['universe_coverage_unknown']}
