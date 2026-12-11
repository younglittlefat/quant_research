"""Compare admitted Rust trend targets at their frozen formation dates."""

import argparse
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path

import pandas as pd

from quant_research.adapters.central import CentralStore, artifact_file_identity
from quant_research.runner import frame_identity
from quant_research_backtest_service.admission import publish_once
from quant_research_backtest_service.protocol import PlanRegistry, digest, parse_json, require
from quant_research_backtest_service.trend_order_contract import financial_execution
from quant_research_backtest_service.trend_round import COHORTS


LANE = 'trend_following'
RESEARCH_NAS = Path('//fnos/backtesting_archive/quant_research/research')
COHORT_ORDER = sorted(COHORTS, key=lambda cohort: (cohort != 'continuous', cohort))


def checked_bytes(path, ref):
    raw = path.read_bytes()
    require(len(raw) == ref['bytes'] and sha256(raw).hexdigest() == ref['sha256'],
            f'frozen evidence differs: {path}')
    return raw


def read_json(path):
    return parse_json(path.read_bytes())


def cas_path(store, ref):
    require(set(ref) == {'sha256', 'bytes'} and digest(ref['sha256'])
            and type(ref['bytes']) is int and ref['bytes'] > 0,
            f'invalid archive reference: {ref}')
    return store.object_path(ref['sha256'])


def cas_json(store, ref):
    return parse_json(checked_bytes(cas_path(store, ref), ref))


def signal_frame(store, proof, role, label):
    entry = proof['signal_tables'][role]['files'][label]
    name = f'{role}-{label}.parquet'
    ref = proof['members'][name]
    require(entry == {'path': f'formations/{name}', 'sha256': ref['sha256']},
            f'formation member reference differs: {name}')
    return pd.read_parquet(BytesIO(checked_bytes(cas_path(store, ref), ref)))


def dates(values):
    index = pd.DatetimeIndex(values)
    require(len(index) and not index.hasnans and index.is_unique and index.is_monotonic_increasing,
            'invalid formation calendar')
    return index


def signal_targets(store, proof, role, identity):
    name = proof['signal_tables'][role]
    decisions = dates(name['decisions'])
    require(decisions.equals(dates(identity['decision_dates'])), f'{role} decision dates differ from plan')
    targets = signal_frame(store, proof, role, 'targets')
    receipt = signal_frame(store, proof, role, 'receipt')
    date_column = 'formation_date' if 'formation_date' in targets else 'index'
    targets = targets.set_index(date_column)
    sessions = dates(targets.index)
    require(sessions.equals(dates(receipt['formation_date'])) and decisions.isin(sessions).all(),
            f'{role} target and receipt calendars differ')
    require(frame_identity(targets) == identity['targets']
            and frame_identity(receipt) == identity['formation_receipt'],
            f'{role} target or receipt differs from account identity')
    return targets.loc[decisions]


def event_summary(store, proof, role, decision_days):
    if 'formation_trace' not in proof['signal_tables'][role]['files']:
        return {}
    trace = signal_frame(store, proof, role, 'formation_trace')
    days = dates(trace['formation_date'])
    require(days.equals(decision_days), f'{role} trace dates differ from decision dates')
    events = {}
    for field, values in trace.drop(columns='formation_date').items():
        observed = values.dropna()
        if len(observed) and pd.api.types.is_bool_dtype(observed.infer_objects()):
            event_days = days[values.eq(True)].strftime('%Y-%m-%d').tolist()
            events[field] = {'count': len(event_days), 'dates': event_days}
    return events


def compare_cohort(round_dir, cohort, ref, settings, prepared):
    store = CentralStore(prefix=settings['store_prefix'], archive_root=settings['archive_root'])
    plan_path = Path(ref['path'])
    if not plan_path.is_file():
        plan_path = cas_path(store, {key: ref[key] for key in ('sha256', 'bytes')})
    plan = parse_json(checked_bytes(plan_path, ref))
    PlanRegistry([plan])
    source = financial_execution(plan)
    require(plan['runner'] == 'historical' and plan['task_id'] == round_dir.parent.name
            and plan['lane'] == LANE and plan['build_sha256'] == settings['build_sha256']
            and source['cohort'] == cohort, f'{cohort} is not a registered Rust trend plan for this round')
    execution = plan['execution']
    admission_ref = execution['admission_ref']
    if prepared:
        require(all(prepared[key] == plan[key] for key in ('trial_id', 'definition_sha256', 'build_sha256'))
                and prepared['admission_ref'] == admission_ref and prepared['accounts'] == len(plan['accounts']),
                f'{cohort} preparation differs from plan')
    release = Path(ref['path']).parent.parent
    admission_path = release / 'order-admissions' / f"{admission_ref['sha256']}.json"
    if not admission_path.is_file():
        admission_path = cas_path(store, admission_ref)
    admission = parse_json(checked_bytes(admission_path, admission_ref))
    require(admission['schema'] == 'qr-research-order-admission-v2'
            and all(admission[key] == plan[key] for key in ('trial_id', 'task_id', 'lane', 'build_sha256'))
            and admission['accounts'] == execution['accounts'] and admission['source_execution'] == source
            and admission['strategy_ref'] == source['definition_ref']
            and admission['market_ref'] == source['runtime_ref'],
            f'{cohort} admission differs from plan')

    proof = cas_json(store, admission['formation_ref'])
    proof.pop('accounts')  # Stateful order trace does not define the formation change.
    study_ref = proof['formed_study_ref']
    study = cas_json(store, study_ref)
    require(proof['schema'] == 'qr-order-formation-v1'
            and proof['order_formation_build'] == plan['build_sha256']
            and study['schema'] == 'qr-formed-research-study-v1'
            and all(study[key] == admission[key] for key in
                    ('task_id', 'lane', 'formation_contract', 'source_execution',
                     'accounts', 'strategy_ref', 'market_ref'))
            and study['matrix_ref'] == proof['required_matrix_ref']
            and cas_json(store, study['matrix_ref']) == plan['accounts'],
            f'{cohort} formation study differs from admission')
    require(artifact_file_identity(cas_path(store, study['formation_ref'])) == study['formation_ref'],
            f'{cohort} source formation proof differs from study')
    definition = parse_json(checked_bytes(round_dir / 'definition-v1.json', study['strategy_ref']))
    candidates, controls = definition['candidates'], definition['controls']
    require(definition['task_id'] == plan['task_id'] and definition['candidate_id'] == source['candidate']
            and set(candidates) == set(controls) and set(candidates.values()) == set(study['candidate_roles'])
            and {role for peers in controls.values() for role in peers} <= set(study['control_roles']),
            f'{cohort} comparison roles differ from the frozen study')
    identities = {row['role']: row['account_identity']['identity']
                  for row in execution['accounts'] if row['scenario'] == 'normal'}
    roles = set(candidates.values()) | {role for peers in controls.values() for role in peers}
    targets = {role: signal_targets(store, proof, role, identities[role]) for role in sorted(roles)}
    comparisons = {}
    for item_id, role in candidates.items():
        candidate = targets[role]
        compared = {}
        for peer in controls[item_id]:
            other = targets[peer]
            require(candidate.index.equals(other.index) and candidate.columns.equals(other.columns),
                    f'{cohort} {item_id} and {peer} have different dates or assets')
            changed = candidate.index[candidate.ne(other).any(axis=1)].strftime('%Y-%m-%d').tolist()
            compared[peer] = {'count': len(changed), 'dates': changed}
        row = {'role': role, 'formation_dates': candidate.index.strftime('%Y-%m-%d').tolist(),
               'changed_vs': compared}
        events = event_summary(store, proof, role, candidate.index)
        if events:
            row['recorded_events'] = events
        comparisons[item_id] = row
    return {'trial_id': plan['trial_id'], 'definition_sha256': plan['definition_sha256'],
            'plan_ref': ref, 'admission_ref': admission_ref, 'admitted_formation_ref': admission['formation_ref'],
            'study_ref': study_ref, 'formation_ref': study['formation_ref'], 'candidates': comparisons}


def check_round(round_dir):
    transport_path = round_dir / 'service-transport-v1.json'
    transport = read_json(transport_path) if transport_path.is_file() else None
    if transport:
        require(transport['task_id'] == round_dir.parent.name and transport['lane'] == LANE,
                'service transport differs from round')
    result = {'task_id': round_dir.parent.name, 'cohorts': {}, 'pending_cohorts': []}
    for cohort in COHORT_ORDER:
        prepared_path = round_dir / 'order-formation' / cohort / 'prepared.json'
        prepared = read_json(prepared_path) if prepared_path.is_file() else None
        ref = transport['plan_refs'].get(cohort) if transport else None
        if prepared:
            require(prepared['cohort'] == cohort and prepared['task_id'] == result['task_id']
                    and prepared['lane'] == LANE and (ref is None or ref == prepared['plan_ref']),
                    f'{cohort} preparation differs from transport')
            ref = prepared['plan_ref']
        if ref is None:
            result['pending_cohorts'].append(cohort)
            continue
        settings = transport or read_json(Path(ref['path']).parent.parent / 'installation.json')
        result['cohorts'][cohort] = compare_cohort(round_dir, cohort, ref, settings, prepared)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--round-dir', type=Path, required=True)
    parser.add_argument('--output', type=Path, help='New JSON within this research NAS round directory. Default: stdout.')
    args = parser.parse_args()
    round_dir = args.round_dir.resolve(strict=True)
    output = None
    if args.output:
        output = (round_dir / args.output).resolve()
        require(round_dir.is_relative_to(RESEARCH_NAS.resolve(strict=True))
                and output.is_relative_to(round_dir) and output.suffix.lower() == '.json',
                'output must be a new JSON file within the specified research NAS round directory')
    result = json.dumps(check_round(round_dir), ensure_ascii=False, indent=2) + '\n'
    if output is None:
        print(result, end='')
    else:
        publish_once(output, result.encode('utf-8'))


if __name__ == '__main__':
    main()
