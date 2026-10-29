"""Read a FIRE batch's original review packet and two full saved accounts.

This prepares observations for Root; it never signs, writes Central, promotes a
strategy, or replaces the original machine gates. All output is on the NAS.
"""
import argparse
import json
from collections import defaultdict
from pathlib import Path

from quant_research.adapters.storage import RunStore
from quant_research.core.nas_paths import resolved_nas_unc
from run_native_fire_batch import read, reference, save


ROLE_KEYS = (
    'sessions', 'first_session', 'last_session', 'metrics', 'end', 'cash_mean',
    'stock_mean', 'fee', 'tax', 'cost', 'paid', 'net_paid', 'withdrawal',
    'unmet', 'forced', 'reserve_breaches', 'turnover', 'orders', 'fills',
    'status', 'partial', 'odd_lots', 'capacity_max', 'stock_net',
    'noncash_right_net', 'bond_and_other_net', 'drawdown', 'bridges',
)


def prepare(batch_root, output_root, samples):
    assert resolved_nas_unc(batch_root) is not None
    assert resolved_nas_unc(output_root) is not None and not output_root.exists()
    batch = read(reference(batch_root / 'result.json'))
    assert batch['status'] == 'awaiting_Root_review' or (
        batch.get('stage') == 'resume_saved_batch' and batch['status'] in (
            'passed_isolated_stage_only', 'passed_production_stage'))
    computed = read(batch['M_N_result_ref'])
    assert computed['status'] == 'awaiting_Root_review' and computed['formal_PUBLIC'] == 0
    packet = read(batch['Root_review_packet_ref'])
    assert packet['schema'] == 'Root_FIRE_batch_reading_packet_v1'
    assert packet['M_N_result_ref'] == batch['M_N_result_ref']
    assert packet['actual_Root_review_completed'] is False
    assert packet['exceptions'] == computed['failures']
    records = {row['item']: row for row in computed['records']}
    assert len(records) == len(computed['records']) == len(packet['cells'])
    assert 1 <= len(samples) <= 2 and len(set(samples)) == len(samples) and set(samples) <= set(records)
    observations, full = [], []
    for cell in packet['cells']:
        item = cell['item']
        record = records[item]
        summary = read(record['summary_ref'])
        number = read(record['N_ref'])
        qualification = read(record['qualification_ref'])
        assert summary['item'] == number['item'] == item
        assert cell['summary_ref'] == record['summary_ref'] and cell['N_ref'] == record['N_ref']
        assert cell['qualification_ref'] == record['qualification_ref']
        assert cell['pairs'] == number['all_pairs'] and not cell['machine_errors']
        roles = {row['role']: row for row in cell['roles']}
        assert len(roles) == cell['logical_roles'] == summary['logical_roles']
        assert set(roles) == set(summary['full_role_NI']) == set(number['all_role_summaries'])
        assert {'candidate', 'control', 'parent', 'reverse', 'base:candidate'} <= set(roles)
        aliases = defaultdict(list)
        for role, row in roles.items():
            assert row['account_id'] == summary['full_role_NI'][role]['account_id']
            aliases[row['account_id']].append(role)
        alias_rows = [dict(account_id=aid, roles=names) for aid, names in aliases.items() if len(names) > 1]
        primary = {}
        for role in ('candidate', 'control', 'parent', 'reverse', 'base:candidate'):
            value = roles[role]
            primary[role] = dict(ret=value['metrics']['total_return']*100,
                dd=value['metrics']['max_drawdown']*100, fee=value['fee'],
                tax=value['tax'], net_paid=value['net_paid'],
                stock_mean=value['stock_mean']*100, cash_mean=value['cash_mean']*100)
        exceptions, role_overview = [], []
        for role, value in roles.items():
            rights = value['source_and_rights']
            nontrivial_status = {key: count for key, count in value['status'].items()
                                 if key not in ('filled', 'no_quantity_change')}
            exceptions.append(dict(role=role, status=nontrivial_status, unmet=value['unmet'],
                forced=value['forced'], withdrawal=value['withdrawal'],
                reserve_breaches=value['reserve_breaches'], partial=value['partial'],
                odd_lots=value['odd_lots'], source_and_rights=rights))
            fifo = value['machine_FIFO_tax_read']
            if fifo['status'] == 'numeric_FIFO_original_record_ex_sale_rows_exact':
                fifo_view = dict(status=fifo['status'], expected_tax_rows=len(fifo['expected_tax_rows']),
                    entitlements=len(fifo['entitlements']), pending_ending_lots=len(fifo['pending_ending_lots']),
                    pending_tax_is_unpaid_if_not_sold=fifo['pending_tax_is_unpaid_if_not_sold'],
                    economic_or_scientific_certification=fifo['economic_or_scientific_certification'])
            else:
                assert fifo['status'] == 'unresolved_positive_exchange_requires_separate_ancestry_read'
                assert fifo['FIFO_certified'] is False and fifo['pending_tax_lots_certified'] is False
                # Retain the unresolved evidence verbatim for Root. Missing
                # checks are never represented as zero rows or as passed.
                fifo_view = dict(fifo)
            role_overview.append(dict(role=role, **{key:value[key] for key in ROLE_KEYS},
                asset_net=value['asset_net'], monthly=value['monthly'],
                source_and_rights=rights, year_slices=value['year_slices'],
                original_regimes=value['original_regimes'], end_positions=value['end_positions'],
                fifo=fifo_view))
        candidate = roles['candidate']
        observations.append(dict(item=item, summary_ref=record['summary_ref'], N_ref=record['N_ref'],
            primary=primary, scenario_returns={role:value['metrics']['total_return']*100
                for role,value in roles.items()}, exceptions=exceptions, role_overview=role_overview,
            top_assets=sorted(candidate['asset_net'].items(), key=lambda x:x[1], reverse=True)[:3],
            worst_assets=sorted(candidate['asset_net'].items(), key=lambda x:x[1])[:3],
            monthly=candidate['monthly'], source_and_rights=candidate['source_and_rights'],
            qualification=cell['full_original_qualification'], inference=qualification['inference'],
            interventions=qualification['interventions'], pairs=cell['pairs'], full_NI_aliases=alias_rows))
        if item in samples:
            account_root = Path(summary['result_ref']['path']).parents[3] / '_accounts'
            store = RunStore(account_root)
            role_tables = []
            for role, value in summary['full_role_NI'].items():
                tables, manifest = store.load_account(value['account_id'], value['identity'], required=True)
                assert len(tables) == 10 and manifest['audit']['status'] == 'passed'
                role_tables.append(dict(role=role, account_id=value['account_id'],
                    manifest_ref=reference(account_root/'accounts'/value['account_id']/'manifest.json'),
                    tables={name:dict(rows=len(frame), columns=list(frame.columns))
                            for name, frame in tables.items()}, all_full_frames_read=True))
            full.append(dict(item=item, roles=role_tables, logical_tables_read=len(role_tables)*10))
    assert len(full) == len(samples) and set(records) == {row['item'] for row in observations}
    output_root.mkdir(parents=True)
    (output_root/'executed-review-observations.py').write_bytes(Path(__file__).read_bytes())
    result = dict(schema='Root_FIRE_batch_read_observations_v1',
        packet_ref=batch['Root_review_packet_ref'], cells=observations,
        exceptions=packet['exceptions'], full_samples=full, independent_reviewer=False,
        interpretation=('Machine-prepared evidence only; Root must review every role, exception and both full samples, and write individual economic conclusions before signing.'
            if len(samples) == 2 else
            'Machine-prepared evidence only; Root must review every role, exception and the full sample, and write individual economic conclusions before signing.'))
    result_ref = save(output_root/'observations.json', result)
    print(json.dumps(dict(observations_ref=result_ref, cells=len(observations),
        full_samples=[row['item'] for row in full], exceptions=len(packet['exceptions']),
        financial_calls=0, production_SQL_writes=0), ensure_ascii=False), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--batch-root', type=Path, required=True)
    parser.add_argument('--output-root', type=Path, required=True)
    parser.add_argument('--samples', nargs='+', required=True)
    args = parser.parse_args()
    prepare(args.batch_root, args.output_root, args.samples)
