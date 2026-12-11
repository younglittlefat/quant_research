"""Apply the bounded fix without normalizing the existing source line endings."""
from pathlib import Path
root = Path('D:/git/quant-research')
p = root/'src/quant_research/continuity/implementation.py'
data = p.read_bytes()
newline = b'\r\n' if b'\r\n' in data else b'\n'
def replace(old, new):
    global data
    old = old.encode().replace(b'\n', newline)
    new = new.encode().replace(b'\n', newline)
    assert data.count(old) == 1, old
    data = data.replace(old, new, 1)
replace("    require(start in calendar, 'implementation start outside frozen calendar')", """    decision_calendar = calendar
    prior_signal = None
    if start not in calendar:
        require(version == 2 and len(calendar) > 0 and start < calendar[0],
                'implementation start outside frozen calendar')
        market = pd.DatetimeIndex(getattr(getattr(adapter, 'market', None), 'calendar', []))
        require(market.is_unique and market.is_monotonic_increasing and calendar[0] in market,
                'pre-calendar signal needs admitted market calendar')
        first = market.get_loc(calendar[0])
        require(first > 0 and start == market[first-1] and
                calendar.equals(market[first:first+len(calendar)]),
                'implementation start is not the adjacent prior market session')
        decision_calendar = pd.DatetimeIndex([start]).append(calendar)
        prior_signal = {'date': str(start.date()),
                        'market_calendar_sha256': canonical_hash([str(d.date()) for d in market])}""")
replace("    wide = wide.copy(); wide.index = pd.to_datetime(wide.index)", """    wide = wide.copy(); wide.index = pd.to_datetime(wide.index)
    if prior_signal is not None:
        require(start in wide.index, 'pre-calendar signal has no actual frozen target')""")
replace('    indices = calendar.get_indexer(decisions)', '    indices = decision_calendar.get_indexer(decisions)')
replace('    extra = {}', "    extra = {'pre_calendar_signal': prior_signal} if prior_signal is not None else {}")
replace('        effective = intended.reindex(calendar).ffill().shift(delay).fillna(0.)', """        alignment = calendar
        if len(calendar) and start < calendar[0]:
            require(check.get('pre_calendar_signal', {}).get('date') == str(start.date()),
                    'pre-calendar participation lacks frozen signal evidence')
            alignment = pd.DatetimeIndex([start]).append(calendar)
        effective = intended.reindex(alignment).ffill().shift(delay).reindex(calendar).fillna(0.)""")
p.write_bytes(data)
print('Patched', p)