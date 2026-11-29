from types import SimpleNamespace

import pandas as pd

from quant_research_signal_runtime.trend_native_scans import NativeTrendScanner, prepare_native_scanner


def test_native_scan_keeps_inclusive_cut_and_stale_symbols():
    end = pd.Timestamp('2026-01-02')
    start = end - pd.Timedelta(days=500)
    one_day = pd.Timedelta(days=1)

    def prices(*dates):
        return pd.DataFrame({'close': range(len(dates))}, index=pd.DatetimeIndex(dates))

    frames = {
        'established': prices(start - one_day, start, end, end + one_day),
        'stale': prices(end - one_day),
        'unlisted': prices(end + one_day),
    }
    broker = SimpleNamespace(compute_stats=object())
    supertrend = SimpleNamespace(SUPERTREND=object())
    original_stats, original_supertrend = broker.compute_stats, supertrend.SUPERTREND

    def scan(windows, day):
        assert day == '2026-01-02'
        assert broker.compute_stats is not original_stats
        assert supertrend.SUPERTREND is not original_supertrend
        return {symbol: window.index.tolist() for symbol, window in windows.items()}

    scanner = NativeTrendScanner(frames, [('native-signature', scan)], False, broker, None, supertrend)
    assert scanner.scan('2026-01-02') == {
        'native-signature': {'established': [start, end], 'stale': [end - one_day]}
    }
    assert broker.compute_stats is original_stats
    assert supertrend.SUPERTREND is original_supertrend


def test_unrecognized_native_code_keeps_original_scan_path():
    assert prepare_native_scanner({'engine_sha256': 'different'}, None, None) is None
