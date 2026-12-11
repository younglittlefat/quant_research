"""Project documented selection events from the frozen AER and FIRE audits."""
from pathlib import Path
import json
from quant_research_observatory.data import ObservatoryData


def run():
    root = Path(__file__).resolve().parent
    store = ObservatoryData().store
    output = {}
    for folder in ('aer-bias-audit-20261209', 'fire-bias-audit-20261210'):
        prior = root.parent / folder
        bundle = json.loads((prior/'artifact_bundle.json').read_bytes())
        source = bundle['files']['selection.json']['sha256']
        rows = json.loads(store.resolve(source).read_bytes())
        certs = json.loads((prior/'certificates.json').read_bytes())['strategies']
        assert {r['strategy_id'] for r in rows['rows']} == certs.keys()
        events = {}
        for row in rows['rows']:
            event = row['evidence'].get('retrospective_selection')
            if event:
                sid = row['strategy_id']
                ranked = row.get('risk') == 'known_historical_winner_selection' or event.get('status') == 'historically_ranked'
                events[sid] = dict(comparison_digest=certs[sid]['comparison_digest'],
                                   selection_finding='historical_rank_reuse' if ranked else 'documented_retrospective_selection')
        output[rows['lane']] = dict(source_sha256=source, strategies=events)
    (root/'legacy-selection.json').write_text(json.dumps(output, ensure_ascii=False, indent=1)+'\n', encoding='utf8')


if __name__ == '__main__':
    run()
