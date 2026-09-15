"""Read-only comparison of the six source67 pages and frozen source66 API rows."""
from datetime import datetime
from pathlib import Path
import json
import re
import shutil

from quant_research.adapters.storage import read_json, write_json, file_hash
from aer_hkma_history_inspect import Tables, number, printed_number

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'artifacts/aer-hkma-reconciliation-v1'
OLD = ROOT / 'artifacts/aer-hkma-history-v1'


def inspect():
    assert not (OUT / 'artifact_bundle.json').exists()
    receipt = read_json(OUT / 'capture-receipt.json'); assert receipt['calls'] == 6
    api = {r['end_of_date']: r for r in read_json(OLD / 'combined-interbank.json')}
    results = []; pages = []
    for source in receipt['sources']:
        if source['status'] != 'received':
            results.append({'date': source['date'], 'status': 'unavailable'}); continue
        path = OUT / source['file']; assert file_hash(path) == source['sha256']
        parser = Tables(); parser.feed(path.read_text(encoding=source['encoding']))
        text = re.sub(r'\s+', ' ', ' '.join(parser.text))
        clocks = [datetime.strptime(d+' '+t, '%d/%m/%Y %H:%M').isoformat()
            for t, d in re.findall(r'Date and Time\s*\([^)]*\)\s*:\s*(\d{2}:\d{2}),\s*(\d{2}/\d{2}/\d{4})', text)]
        assert len(clocks) == 2
        values = {}; targets = {}; row = api[source['date']]
        table = next(t for t in parser.tables if t[0][0].startswith('Opening Aggregate Balance'))
        for label, field in [('Opening Aggregate Balance', 'opening_balance'), ('Closing Aggregate Balance', 'closing_balance'),
            ('Market Activities', 'market_activities'), ('Interest Payment/Issuance', 'interest_payment'),
            ('Discount Window Reversal', 'discount_window_reversal'), ('Discount Window Today', 'discount_window_activities')]:
            found = [r for r in table if r[0].startswith(label)]; assert len(found) == 1
            values[field] = printed_number(found[0][1])
        table = next(t for t in parser.tables if 'Forecast Aggregate Balance' in ' '.join(t[0]))
        n = 0; suffixes = []
        for r in table[1:]:
            if r[0].startswith('After '): suffix = 'u'; target = r[0]
            else:
                n += 1; suffix = 't' + str(n)
                target = datetime.strptime(r[0], '%d/%m/%Y').strftime('%Y-%m-%d')
            suffixes.append(suffix); targets[suffix] = target
            for i, prefix in enumerate(['forex_trans', 'other_market_activities', 'reversal_of_discount_window',
                'interest_payment_issuance_efbn', 'forecast_aggregate_bal'], 1):
                values[prefix+'_'+suffix] = printed_number(r[i])
        residuals = {'daily': float(values['closing_balance'] - values['opening_balance'] - sum(values[f]
            for f in ['market_activities', 'interest_payment', 'discount_window_reversal', 'discount_window_activities']))}
        current = values['closing_balance']
        for suffix in suffixes:
            forecast = values['forecast_aggregate_bal_'+suffix]
            residuals[suffix] = float(forecast - current - sum(values[f+'_'+suffix]
                for f in ['forex_trans', 'other_market_activities', 'reversal_of_discount_window', 'interest_payment_issuance_efbn']))
            current = forecast
        comparisons = {f: {'page': float(v), 'api': float(number(row[f])), 'equal': v == number(row[f])}
            for f, v in values.items()}
        revision = re.findall(r'Last revision date\s*:\s*(.{0,60})', text)
        note_start = text.find('Market activities include')
        if note_start < 0: note_start = text.find('*')
        notes = [text[max(0, m.start()-140):m.end()+350] for m in re.finditer(r'rounding|update|revis|overnight|forecast|Forex transactions', text, re.I)]
        results.append({'date': source['date'], 'url': source['url'], 'source_sha256': source['sha256'], 'status': 'reviewed',
            'comparisons': comparisons, 'all_compared_api_fields_equal': all(c['equal'] for c in comparisons.values()),
            'page_identity_residuals_hkd_million': residuals, 'forecast_target_labels': targets,
            'forecast_clock_local': clocks[0], 'monetary_base_clock_local': clocks[1], 'timezone': 'Asia/Hong_Kong',
            'revision_text': revision, 'notes_for_manual_review': notes})
        pages.append({'date': source['date'], 'source_sha256': source['sha256'], 'tables': parser.tables, 'text_without_scripts': text})
    write_json(OUT / 'page-readback.json', pages)
    write_json(OUT / 'reconciliation.json', results)
    for name in [Path(__file__).name, 'aer_hkma_history_inspect.py']:
        shutil.copyfile(ROOT / 'tools' / name, OUT / name)
    print(json.dumps([{k: v for k, v in r.items() if k not in ['comparisons', 'notes_for_manual_review']}
        for r in results], ensure_ascii=False))


if __name__ == '__main__': inspect()
