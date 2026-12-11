from pathlib import Path
p=Path('D:/git/quant-research/src/quant_research/continuity/implementation.py');data=p.read_bytes();nl=b'\r\n' if b'\r\n' in data else b'\n'
old='''    gaps = np.diff(indices)
    require(((gaps >= lo) & (gaps <= hi)).all(), 'actual decision cadence leaves mandate',
            observed_gaps=sorted(set(map(int,gaps))), allowed=[lo,hi])'''.encode().replace(b'\n',nl)
new='''    gaps = np.diff(indices)
    monthly_schedule = None
    if version == 2 and adapter.lane == 'financial_sector_tactical_allocation' and (lo, hi) == (21, 21):
        # FSTA's frozen POLICY and execution description require historical
        # month ends; 21 is the legacy nominal holding-period summary. Bind the
        # exact admitted Base schedule, never a widened 14..23-day interval.
        from ..lanes.fsta_definitions import POLICY
        snapshot = getattr(adapter, 'snapshot', None)
        require(snapshot is not None and getattr(adapter, 'sources', {}).get('fsta') == snapshot.identity,
                'FSTA monthly schedule needs its admitted source identity')
        require(len(calendar) >= 3 and calendar.is_unique and calendar.is_monotonic_increasing,
                'FSTA monthly schedule needs its admitted execution calendar')
        native = pd.DatetimeIndex(pd.to_datetime(snapshot.table('base_targets').formation_date).unique()).sort_values()
        require(native.notna().all(), 'invalid native FSTA formation dates')
        # Match the native exclusion of the last partial/non-executable month.
        native = native[native < calendar[-2]]
        expected = pd.DatetimeIndex(calendar.to_series().groupby(calendar.to_period('M')).last())
        expected = expected[expected < calendar[-2]]
        require(native.equals(expected), 'native FSTA source differs from executable month ends')
        expected = native[native >= start]
        require(decisions.equals(expected), 'actual FSTA decisions differ from native monthly schedule')
        target_dates = pd.DatetimeIndex(wide.index[wide.index >= start]).sort_values()
        require(target_dates.equals(expected), 'actual FSTA target dates differ from native monthly schedule')
        monthly_schedule = {'source_identity': snapshot.identity, 'policy_sha256': canonical_hash(POLICY),
                            'formations': len(native),
                            'decision_dates_sha256': canonical_hash([str(d.date()) for d in native])}
    else:
        require(((gaps >= lo) & (gaps <= hi)).all(), 'actual decision cadence leaves mandate',
                observed_gaps=sorted(set(map(int,gaps))), allowed=[lo,hi])'''.encode().replace(b'\n',nl)
assert data.count(old)==1;data=data.replace(old,new)
a=b"    extra = {'pre_calendar_signal': prior_signal} if prior_signal is not None else {}"
z=a+nl+b"    if monthly_schedule is not None: extra['native_monthly_schedule'] = monthly_schedule"
assert data.count(a)==1;data=data.replace(a,z);p.write_bytes(data)
