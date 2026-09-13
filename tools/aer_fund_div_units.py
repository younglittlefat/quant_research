"""Offline unit/clock inventory, with no economic ranking or target generation."""
from decimal import Decimal
from html.parser import HTMLParser
from pathlib import Path
import json, subprocess, sys

import pandas as pd
from quant_research.adapters.storage import read_json, write_json, file_hash


class VisibleText(HTMLParser):
    def __init__(self): super().__init__(); self.depth = 0; self.parts = []
    def handle_starttag(self, tag, attrs):
        if tag in ('script', 'style'): self.depth += 1
    def handle_endtag(self, tag):
        if tag in ('script', 'style'): self.depth -= 1
    def handle_data(self, data):
        if not self.depth and data.strip(): self.parts.append(data.strip())


def inspect(out):
    root = out/'inputs'
    q = read_json(root/'source142/input-qualification.json')
    assert q['source_ready_for_development'] and not q['immutable_first_vintage_certified']
    schedules = read_json(root/'source142/retained-schedules.json')['schedules']
    active = pd.read_parquet(root/'source142/active-schedule-fields.parquet')
    daily = pd.read_parquet(root/'source142/daily-schedule-input.parquet')
    market = read_json(root/'source131/market-validation.json')
    coherence = read_json(root/'source141/source-coherence.json')
    shares = coherence['declared_share_events']; canonical = coherence['canonical_event_comparisons']
    assert len(schedules) == len(canonical) == 62 and len(shares) == 14 and len(active) == 437 and len(daily) == 53768
    path = root/'source131/market127/snapshot44'
    base = pd.read_parquet(path/'base_quotes.parquet'); other = pd.read_parquet(path/'etf_quotes.parquet')
    base_codes = set(base.ts_code)
    other = other.loc[~other.ts_code.isin(base_codes), ['trade_date', 'ts_code', 'raw_close', 'raw_volume']]
    other = other.rename(columns={'raw_close': 'close', 'raw_volume': 'volume'})
    quotes = pd.concat([base[['trade_date', 'ts_code', 'close', 'volume']], other], ignore_index=True)
    quotes.trade_date = pd.to_datetime(quotes.trade_date)
    assert not quotes.duplicated(['trade_date', 'ts_code']).any()
    quotes = quotes.set_index(['trade_date', 'ts_code'])
    by_id = {s['schedule_id']: s for s in schedules}; assert len(by_id) == 62
    crossings = []
    for s in schedules:
        matched = [x for x in canonical if x['event']['event_id'] in s['canonical_event_ids']]
        assert matched and all(x['status'] == 'within_one_tick' for x in matched)
        events = [e for e in shares if e['ts_code'] == s['ts_code'] and
                  pd.Timestamp(s['conditional_available_at']).date() <= pd.Timestamp(e['effective_date']).date() <= pd.Timestamp(s['ex_date']).date()]
        crossings.append({'schedule_id': s['schedule_id'], 'events': events,
            'ex_date': s['ex_date'], 'provider_cash_per_ex_date_share': s['div_cash_cny_per_share'],
            'canonical_event_ids': s['canonical_event_ids']})
    rows = []
    for row in active.itertuples():
        s = by_id[row.schedule_id]; date = pd.Timestamp(row.formation_date).normalize(); ex_date = pd.Timestamp(s['ex_date'])
        cutoff = (date+pd.Timedelta(hours=23, minutes=59)).tz_localize('Asia/Shanghai')
        assert pd.Timestamp(s['conditional_available_at']) <= cutoff
        assert Decimal(str(row.div_cash_cny_per_share)) == Decimal(str(s['div_cash_cny_per_share']))
        events = [e for e in shares if e['ts_code'] == row.code and min(date, ex_date) < pd.Timestamp(e['effective_date']) <= max(date, ex_date)]
        factor = Decimal(1); late = []; clocks = []
        for e in events:
            ratio = Decimal(str(e['ratio'])); assert ratio.is_finite() and ratio > 0
            factor = factor*ratio if date < ex_date else factor/ratio
            clock = (pd.Timestamp(e['known_date'])+pd.Timedelta(days=1)).tz_localize('Asia/Shanghai')
            clocks.append({'event_id': e['event_id'], 'conditional_available_at': clock.isoformat(), 'source_sha256': e['source_sha256']})
            if clock > cutoff: late.append(e['event_id'])
        price = quotes.loc[(date, row.code)]
        close = Decimal(str(price['close'])); assert close.is_finite() and close > 0
        cash = Decimal(str(s['div_cash_cny_per_share'])); ready = not late
        current_cash = cash*factor if ready else None
        rows.append({'formation_date': date, 'code': row.code, 'schedule_id': row.schedule_id,
            'raw_close': float(close), 'observed_quote': bool(price['volume'] > 0), 'provider_cash_per_ex_date_share': float(cash),
            'unit_factor_ex_post_diagnostic': str(factor), 'basis_clocks': json.dumps(clocks),
            'late_basis_ids': late, 'share_unit_and_clock_ready': ready,
            'cash_per_current_share': None if current_cash is None else float(current_cash),
            'cash_to_raw_close': None if current_cash is None else float(current_cash/close),
            'source_scope': 'conditional_retained_provider_cash_and_declared_share_actions_not_first_vintage'})
    frame = pd.DataFrame(rows); frame.to_parquet(out/'active-share-unit-input.parquet', index=False)
    # Independently enumerate each event's calendar intersection, without using
    # the per-row factor loop; this detects missed pre-ex-date share crossings.
    expected = set()
    for s in schedules:
        for e in shares:
            if e['ts_code'] != s['ts_code']: continue
            effective = pd.Timestamp(e['effective_date']); ex_date = pd.Timestamp(s['ex_date'])
            available = pd.Timestamp(e['known_date'])+pd.Timedelta(days=1)
            for d in pd.to_datetime(active.loc[active.schedule_id.eq(s['schedule_id']), 'formation_date']):
                between = (d < effective <= ex_date) or (ex_date < effective <= d)
                if between and d < available: expected.add((s['schedule_id'], d.strftime('%Y-%m-%d'), e['event_id']))
    actual = {(r['schedule_id'], r['formation_date'].strftime('%Y-%m-%d'), event) for r in rows for event in r['late_basis_ids']}
    assert actual == expected
    missing = frame.loc[~frame.share_unit_and_clock_ready].copy()
    write_json(out/'share-unit-inventory.json', {'schedule_checks': crossings,
        'metrics': {'schedules': len(schedules), 'declared_share_events': len(shares), 'active_rows': len(frame),
            'crossing_schedules': sum(bool(r['events']) for r in crossings), 'unit_clock_ready_rows': int(frame.share_unit_and_clock_ready.sum()),
            'late_basis_rows': len(missing), 'non_observed_quote_rows': int((~frame.observed_quote).sum()),
            'independent_late_basis_keys_equal': True, 'new_accounts': 0, 'network_calls': 0},
        'missing_rows': [{**r, 'formation_date': str(pd.Timestamp(r['formation_date']).date())} for r in missing.to_dict('records')],
        'source_ready_for_development': len(missing) == 0,
        'qualification_scope': 'Provisional unit/clock diagnostic pending full original-notice review;142raw schedule qualification retained.',
        'immutable_first_vintage_certified': False, 'candidate_designed': False})
    original = out/'original-review'; original.mkdir()
    pdf = path/'proofs/9b7a9c3b87511b0f_159922_split_cash_pre_20241129.pdf'
    runtime = read_json(out/'provenance/preflight.json')['pdf_runtime']
    code = """import json,sys
from pypdf import PdfReader
r=PdfReader(sys.argv[1])
with open(sys.argv[2],'w',encoding='utf-8') as f:
 json.dump({'pages':[p.extract_text() for p in r.pages],'metadata':{str(k):str(v) for k,v in dict(r.metadata or {}).items()}},f,ensure_ascii=False,indent=2)
"""
    command = [runtime['python'], '-B', '-c', code, str(pdf), str(original/'pdf-text.json')]
    extraction = subprocess.run(command, capture_output=True, timeout=60)
    (original/'extract-stdout.txt').write_bytes(extraction.stdout); (original/'extract-stderr.txt').write_bytes(extraction.stderr)
    assert extraction.returncode == 0
    rendering = subprocess.run([runtime['pdftoppm'], '-r', '110', '-png', str(pdf), str(original/'page')], capture_output=True, timeout=60)
    (original/'render-stdout.txt').write_bytes(rendering.stdout); (original/'render-stderr.txt').write_bytes(rendering.stderr)
    assert rendering.returncode == 0
    pages = read_json(original/'pdf-text.json')['pages']; images = sorted(original.glob('page-*.png')); assert len(images) == len(pages)
    write_json(original/'process.json', {'pdf_sha256': file_hash(pdf), 'pages': len(pages),
        'extraction_command': command, 'extract_returncode': extraction.returncode, 'render_returncode': rendering.returncode,
        'page_images': [{'name': p.name, 'sha256': file_hash(p)} for p in images], 'runtime': runtime})
    html = path/'proofs/0b5f00a40b69f750_159922_split_cash_ex_20241202.html'; raw = html.read_bytes()
    try: text = raw.decode('utf-8-sig'); encoding = 'utf-8-sig'
    except UnicodeDecodeError: text = raw.decode('gb18030'); encoding = 'gb18030'
    parser = VisibleText(); parser.feed(text)
    write_json(original/'html-text.json', {'source_sha256': file_hash(html), 'decoding': encoding, 'text': '\n'.join(parser.parts)})
    print(json.dumps({'unit_metrics': read_json(out/'share-unit-inventory.json')['metrics'], 'pdf_pages': len(pages)}, ensure_ascii=False), flush=True)


if __name__ == '__main__': inspect(Path(sys.argv[1]))
