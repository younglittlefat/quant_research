"""Recompute a first ETF order from its formation close for each formerly green ETF candidate."""
import json
from timing import Audit, HERE


def run():
    audit = Audit()
    timing = json.loads((HERE/'timing.json').read_bytes())
    records = {}
    for strategy in timing['rows']:
        current = next((e for e in strategy['evidence'] if e['cohort'] == 'continuous'
                        and e.get('formation', {}).get('universe') == 'dynamic_etf'), None)
        if current is None:
            continue
        record = {key: current[key] for key in ('comparison_id', 'result_sha256', 'account_id')}
        try:
            record['order'] = audit.etf_open_probe(current)
        except (KeyError, ValueError, RuntimeError) as error:
            record['limit'] = str(error)
        records[strategy['strategy_id']] = record
    assert len(records) == 25
    (HERE/'etf-order-readback.json').write_text(json.dumps(records, ensure_ascii=False, indent=1)+'\n', encoding='utf8')
    print('read backs:', len(records), 'reproduced:', sum('order' in r for r in records.values()))


if __name__ == '__main__':
    run()
