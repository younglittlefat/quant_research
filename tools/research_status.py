"""Read shared research memory; --offline reads the frozen Git projection."""
import argparse
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]


def read(path):
    return json.loads(path.read_text(encoding='utf-8'))


def lookup(lane=None, item=None):
    registration=read(ROOT/'reports/latest.json')
    default=read(ROOT/'reports'/registration['release']/'research_summary.json')
    registrations={name:{'release':registration['release'],'effective_run':registration['effective_run']} for name in default['lanes']}
    registrations.update(registration.get('lane_releases',{}))
    summaries={};indexes={};rows=[];decisions=[];stats={}
    for name,ref in registrations.items():
        release=ROOT/'reports'/ref['release']
        for filename,key in [('research_summary.json','summary_sha256'),('decision_index.json','decision_sha256')]:
            if key in ref and hashlib.sha256((release/filename).read_bytes()).hexdigest()!=ref[key]:
                raise ValueError('Published evidence changed: '+name+'/'+filename)
        if ref['release'] not in summaries:
            summaries[ref['release']]=read(release/'research_summary.json')
            indexes[ref['release']]=read(release/'decision_index.json')['decisions']
        summary=summaries[ref['release']]
        rows.extend(r for r in summary['results'] if r['lane']==name)
        decisions.extend(d for d in indexes[ref['release']] if d['lane']==name)
        stats[name]=summary['lanes'][name]
    if lane and lane not in stats:
        raise ValueError('Unknown lane: ' + lane)
    selected = [r for r in rows if (lane is None or r['lane'] == lane)
                and (item is None or r['item_id'] == item)]
    if not selected:
        raise ValueError('No matching research item')
    selected_lanes={r['lane'] for r in selected}
    selected_releases={registrations[name]['release'] for name in selected_lanes}
    release_name=next(iter(selected_releases)) if len(selected_releases)==1 else 'per-lane-latest'
    release=ROOT/'reports'/release_name
    output = {
        'release': release_name, 'effective_runs':{name:registrations[name]['effective_run'] for name in sorted(selected_lanes)},
        'evidence_stage': 'historical_exploration',
        'review_depth':{name:summaries[registrations[name]['release']]['review_depth'] for name in sorted(selected_lanes)},
        'full_deep_review_completed': all(summaries[r]['full_deep_review_completed'] for r in selected_releases),
        'handoff': str(ROOT / 'docs/agent-handoff.md'),
        'deep_review_plan': str(ROOT / 'docs/deep-review-plan.md'),
        'availability_scope': 'File existence only; not a replacement for hash/integrity audit.',
    }
    if item:
        row = selected[0]
        decision = next(d for d in decisions if d['item_id'] == item)
        detail = ROOT / decision['evidence'].replace('\\', '/')
        output['item'] = row
        output['decision'] = decision
        output['local_detail'] = {'path': str(detail), 'present': detail.is_file()}
        deep = next(s for s in read(release/'deep_evidence.json')['items'] if s['item_id']==item)
        output['deep_diagnostics'] = {k:deep[k] for k in ['net_active_pnl_cny','fixed_fill_gross_active_pnl_cny','fee_tax_saving_cny','candidate','control','cashflow'] if k in deep}
        output['deep_diagnostics']['basis'] = 'Historical fixed-fill attribution; not a new investable zero-cost account.'
        persistence=read(release/'persistence_diagnostic.json') if (release/'persistence_diagnostic.json').exists() else []
        output['additional_diagnostic_comparisons'] = [
            {'question':'persistent matched control','comparison':d['comparison'],'scope':d['scope']}
            for d in persistence if d['item']==item]
        if 'trace' in deep:output['decision_trace']=deep['trace']
    else:
        output['lanes'] = []
        for name, lane_stats in stats.items():
            if lane is not None and name != lane:
                continue
            lane_rows = [r for r in selected if r['lane'] == name]
            output['lanes'].append({
                'lane': name, **lane_stats,
                'watch_items': [r['item_id'] for r in lane_rows if r['decision']=='watch_insufficient_evidence'],
                'blocked_execution_items': [r['item_id'] for r in lane_rows if r['decision']=='blocked_execution_contract'],
                'closed_exact_designs': sum(r['decision'] == 'close_exact_design' for r in lane_rows),
                'report': str(ROOT/'reports'/registrations[name]['release']/(name + '.md')),
            })
    output['archive_receipts'] = [str(ROOT/'reports'/r/'archive_manifest.json') for r in sorted(selected_releases)]
    return output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--lane', help='Canonical lane id; omit for all registered latest lanes')
    parser.add_argument('--item', help='For example A196-12, F40-04, T42-05, E53-12')
    parser.add_argument('--offline',action='store_true',help='Read the frozen Git report projection')
    args = parser.parse_args()
    try:
        if args.offline:
            result = lookup(args.lane, args.item)
            result['source']='frozen_git_projection'
        else:
            from quant_research.adapters.central import published_memory,CentralStore
            memory=published_memory(offline=False)
            selected=[d for d in memory['decisions'] if (not args.lane or d['lane']==args.lane) and (not args.item or d['item_id']==args.item)]
            result={'source':'shared_mysql','memory_revision':memory['source_sha256'],'decisions':selected,
                    'legacy':CentralStore().legacy_search(query=args.item or '',lane=args.lane,limit=5)}
    except ValueError as error:
        parser.error(str(error))
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(encoding='utf-8')
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
