"""Small read-only lookup of committed research conclusions; stdlib only."""
import argparse
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
REGISTRATION = json.loads((ROOT/'reports/latest.json').read_text(encoding='utf-8'))
RELEASE = ROOT / 'reports' / REGISTRATION['release']


def read(path):
    return json.loads(path.read_text(encoding='utf-8'))


def lookup(lane=None, item=None):
    summary = read(RELEASE / 'research_summary.json')
    decisions = read(RELEASE / 'decision_index.json')['decisions']
    rows = summary['results']
    if lane and lane not in summary['lanes']:
        raise ValueError('Unknown lane: ' + lane)
    selected = [r for r in rows if (lane is None or r['lane'] == lane)
                and (item is None or r['item_id'] == item)]
    if not selected:
        raise ValueError('No matching research item')
    output = {
        'release': REGISTRATION['release'], 'effective_run': REGISTRATION['effective_run'],
        'evidence_stage': 'historical_exploration',
        'review_depth': summary['review_depth'],
        'full_deep_review_completed': summary['full_deep_review_completed'],
        'handoff': str(ROOT / 'docs/agent-handoff.md'),
        'deep_review_plan': str(ROOT / 'docs/deep-review-plan.md'),
        'post_release_audit': str(RELEASE / 'historical_audit/verification_summary.json'),
        'availability_scope': 'File existence only; not a replacement for hash/integrity audit.',
    }
    if item:
        row = selected[0]
        decision = next(d for d in decisions if d['item_id'] == item)
        detail = ROOT / decision['evidence'].replace('\\', '/')
        output['item'] = row
        output['decision'] = decision
        output['local_detail'] = {'path': str(detail), 'present': detail.is_file()}
        deep = next(s for s in read(RELEASE/'deep_evidence.json')['items'] if s['item_id']==item)
        output['deep_diagnostics'] = {k:deep[k] for k in ['net_active_pnl_cny','fixed_fill_gross_active_pnl_cny','fee_tax_saving_cny','candidate','control','cashflow'] if k in deep}
        output['deep_diagnostics']['basis'] = 'Historical fixed-fill attribution; not a new investable zero-cost account.'
        output['additional_diagnostic_comparisons'] = [
            {'question':'persistent matched control','comparison':d['comparison'],'scope':d['scope']}
            for d in read(RELEASE/'persistence_diagnostic.json') if d['item']==item]
    else:
        output['lanes'] = []
        for name, stats in summary['lanes'].items():
            if lane is not None and name != lane:
                continue
            lane_rows = [r for r in selected if r['lane'] == name]
            output['lanes'].append({
                'lane': name, **stats,
                'watch_items': [r['item_id'] for r in lane_rows if r['decision']=='watch_insufficient_evidence'],
                'blocked_execution_items': [r['item_id'] for r in lane_rows if r['decision']=='blocked_execution_contract'],
                'closed_exact_designs': sum(r['decision'] == 'close_exact_design' for r in lane_rows),
                'report': str(RELEASE / (name + '.md')),
            })
    output['archive_receipt'] = str(RELEASE / 'archive_manifest.json')
    return output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--lane', help='Canonical lane id; omit for all four lanes')
    parser.add_argument('--item', help='For example A196-12, F40-04, T42-05, E53-12')
    args = parser.parse_args()
    try:
        result = lookup(args.lane, args.item)
    except ValueError as error:
        parser.error(str(error))
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(encoding='utf-8')
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
