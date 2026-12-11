"""Parent's read-only first economic reviews of the final two Round8 lanes."""
from pathlib import Path
import pandas as pd

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json, write_json, file_hash, json_value
from quant_research.continuity.session import reference
from quant_research.core.evaluation import metrics

ROOT = Path(__file__).resolve().parents[3]
CASES = [
    ('fsta', 'financial_sector_tactical_allocation', 'research-da4585f7dd864c5c93b0c113bb91b053',
     'FSTA08-01', 'review.md',
     'Code checked: 63-session local high, 126-session fraction below high (not uninterrupted duration), one-session lag, subindustry rank/renormalization. Actual Base is direct removal parent. Native adjusted-price continuous-share research model; 20bps all-in cost has no separate tax/commission fields.'),
    ('emn', 'equity_market_neutral', 'research-3eb15588c5a74c969b83dd79908c5d3d',
     'EMN55-01', 'review-corrected.md',
     'Annual change in accrual-to-assets compared with the actual same-cohort parent formula and EMN42-B1. Base universe differs, so no pure information causal claim. Corrected attribution is net including fees/dividend taxes. This implementation is long-only residual selection; no fabricated shorting or power computation.'),
]

for short, lane, run_id, item, filename, interpretation in CASES:
    work = Path('D:/git/quant-research-r8-'+short)
    store = CentralStore()
    body, revision = store.get('research_session', lane+'/'+run_id)
    spec = next(s for s in body['comparisons'] if s.get('item_id') == item)
    report = work/'reports'/run_id/'candidates'/item/filename
    assert report.is_file()
    checked, output = [reference(report)], {}
    roles = spec['pairs']['base:'+spec['candidate_role']]
    for role in roles:
        row = spec['accounts'][role]
        path = Path(spec['account_root'])/'accounts'/row['account_id']/'manifest.json'
        manifest = read_json(path)
        assert manifest['identity'] == row['identity'] and manifest['audit']['status'] == 'passed'
        checked.append(reference(path))
        for table in manifest['tables'].values():
            actual = path.parent/table['file']
            assert file_hash(actual) == table['sha256']
            checked.append(reference(actual))
        frame = pd.read_parquet(path.parent/manifest['tables']['daily_equity']['file'])
        output[role] = {'manifest_ref': reference(path), 'metrics': json_value(metrics(frame.daily_return)),
                        'tables_checked': len(manifest['tables'])}
    receipt = ROOT/'reports/research-efficiency-round8/receipts'/(short+'-first-review-parent-check.json')
    assert not receipt.exists()
    write_json(receipt, {'run_id': run_id, 'candidate': item, 'review_ref': reference(report),
                         'recomputed': output, 'interpretation_checked': interpretation,
                         'status': 'passed_with_original_qualification_failures_retained'})
    store.archive_evidence([*checked, reference(receipt)], ROOT)
    print(short, 'first review and original candidate/Base tables checked', flush=True)
