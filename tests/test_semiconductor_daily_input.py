from datetime import datetime, timedelta, timezone
import pytest
from aer_semiconductor_daily_fields import pdf_clock, html_clock, choose, effective_events


def test_explicit_pdf_and_html_timezone_boundaries():
    expected=datetime(2024,7,9,15,26,29,tzinfo=timezone.utc)
    assert pdf_clock("D:20240709152629Z00'00'")==expected
    assert pdf_clock("D:20240709112629-04'00'")==expected
    assert pdf_clock("D:20240709205629+05'30'")==expected
    assert html_clock('2024-07-09T23:26:29+08:00')==expected
    for value in ['D:20240709152629','D:20240709',"D:20240709152629+05'90'"]:
        with pytest.raises(ValueError): pdf_clock(value)
    with pytest.raises(ValueError): html_clock('2024-07-09T15:26:29')


def test_late_old_report_cannot_regress_latest_period_and_exact_clock_is_inclusive():
    stamp=datetime(2026,1,1,tzinfo=timezone.utc)
    records=[{'period':'2025-11','available_at':stamp},
             {'period':'2025-10','available_at':stamp+timedelta(days=2)},
             {'period':'2025-12','available_at':stamp},
             {'period':'2026-01','available_at':stamp+timedelta(days=3)}]
    assert choose(records,stamp-timedelta(microseconds=1)) is None
    assert choose(records,stamp)['period']=='2025-12'
    assert choose(records,stamp+timedelta(days=2))['period']=='2025-12'
    assert [r['period'] for r in effective_events(records)]==['2025-12','2026-01']
