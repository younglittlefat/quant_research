"""Freeze a same-universe trend protocol and bind its admitted plans to the central task."""
import argparse
from collections import Counter
from copy import deepcopy
from datetime import datetime, timezone

from quant_research.adapters.central import installed_publications
from quant_research.adapters.storage import RunStore, read_json
from quant_research.continuity import session
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity.provider_binding import _signed_service_scope, reference
from quant_research.core.experiment import canonical_hash
from quant_research_backtest_service.trend_round import common_roles, suite_roles
from ops.backtest_service.publish_trend_round import (WORKSPACE, _archive_files, _is_absolute_offensive,
                                                     _retain_exact, validate_absolute_offensive_opponent)


def _stop_rule(criteria):
    if _is_absolute_offensive(criteria):
        route, = criteria['routes']
        item = criteria['research_opponent']['item_id']
        continuous = route['continuous_annual_return_min']
        annual = route['session_weighted_independent_annual_return_min']
        drawdown = route['continuous_max_drawdown_magnitude_max']
        sharpe = route['continuous_sharpe_min']
        return (f'研究对手为 {item}。普通连续账户净年化至少 {continuous:.0%}，'
                f'七个独立年度按交易会话数加权的普通净年化至少 {annual:.0%}，'
                f'普通连续账户最大回撤幅度至多 {drawdown:.0%}，夏普至少 {sharpe:.2f}。'
                '四项均按未舍入值判定。首个命中轮完成账表核验、经济复盘、中央交付和归档回读后停止。')
    return ('固定对手为 TS82-05。连续净年化和七年度交易日加权净年化均至少30%，'
            '连续最大回撤至少浅5个百分点且夏普至少高0.10。')


def declared_visibility(lane, frozen, existing):
    if existing is None:
        return dict(freeze_ts=frozen, prior_results_visible=installed_publications(lane, frozen))
    return {k: existing[k] for k in ('freeze_ts', 'prior_results_visible') if k in existing}


def declare(ledger, task, folder, previous, protocol_file):
    protocol = read_json(protocol_file)
    number = task['round_number']
    if (protocol['task_id'], protocol['round_number']) != (task['run_id'], number):
        raise ValueError('Protocol does not belong to this active study')
    old = read_json(previous / 'definition-v1.json')
    evidence = RunStore(folder)
    _retain_exact(folder / 'protocol-v1.json', protocol_file.read_bytes())
    candidates, controls, experiments, classes = {}, {}, {}, {}
    roles = {key: old['roles'][key] for key in sorted(common_roles(old))}
    controls_text = protocol['control_labels']
    roles.update({key: {'mechanism': value, 'parameters': {}}
                  for key, value in protocol['control_mechanisms'].items()})
    lines = ['# ' + protocol['title'], '', protocol['capital'], '', protocol['clock'],
             '', protocol['constraints'], '', protocol['history'], '', _stop_rule(protocol['criteria'])]
    for index, spec in enumerate(protocol['candidates'], 1):
        item = f'TS{number}-{index:02d}'
        role = 'candidate' if index == 1 else f'candidate_{index:02d}'
        candidates[item], controls[item], classes[item] = role, spec['controls'], spec['classification']
        roles[role] = {'mechanism': spec['mechanism'], 'parameters': {}}
        peers = '、'.join(controls_text[key] for key in spec['controls'])
        experiments[role] = dict(old['experiment'], item_id=item, round_number=number,
                                 comparison=peers, formula_key='trend_spiral:' + spec['mechanism'],
                                 **{k: spec[k] for k in ('mechanism','formula','hypothesis','falsifier','historical_delta')})
        lines.extend(['', f'## {item} {spec["title"]}', '', spec['formula'], '', spec['hypothesis'],
                      '', '资金对照为' + peers + '。', '', spec['historical_delta'], '', spec['falsifier']])
    data = ('\n'.join(lines) + '\n').encode()
    _retain_exact(folder / 'research-plan.md', data)
    _retain_exact(protocol_file.parent / 'plan.md', data)
    counts = Counter(name for peers in controls.values() for name in peers)
    path = folder / 'definition-v1.json'
    existing = read_json(path) if path.exists() else None
    frozen = existing['frozen_at'] if existing is not None else datetime.now(timezone.utc).isoformat()
    for field in ('freeze_ts', 'prior_results_visible'):
        old.pop(field, None)
    definition = dict(old, task_id=task['run_id'], round_number=number, frozen_at=frozen,
                      candidate_id=f'TS{number}-batch', candidates=candidates, controls=controls,
                      roles=roles, experiment=experiments['candidate'], experiments=experiments,
                      classifications=classes, criteria=protocol['criteria'],
                      budgeted_control_policy='直接消融、固定对手、被动和部署基准分别实账。',
                      shared_direct_controls=sorted(k for k, v in counts.items() if v > 1),
                      historical_exposure=protocol['history'], research_plan_ref=reference(folder/'research-plan.md'),
                      frozen_protocol_ref=reference(folder/'protocol-v1.json'), interpretation_ref=reference(folder/'protocol-v1.json'),
                      history_parent_definition_ref=reference(previous/'definition-v1.json'))
    definition.update(declared_visibility(task['lane'], frozen, existing))
    suite_roles(definition, definition['candidate_id'])
    if _is_absolute_offensive(definition['criteria']):
        validate_absolute_offensive_opponent(definition)
    evidence.freeze(path.name, definition)
    owner = read_json(previous/'owner-scope.json')
    owner.update(task_id=task['run_id'], owner_instructions=protocol['owner_instructions'],
                 prior_authorization_ref=reference(previous/'owner-scope.json'),
                 scope_reference=reference(folder/'research-plan.md'), universe_scope=protocol['constraints'])
    if _is_absolute_offensive(definition['criteria']):
        owner['operator_authorization'] = ('Use the default Rust order service for the frozen trend study. '
                                           'Verify the engineering receipts and register the research deliveries.')
    evidence.freeze('owner-scope.json', owner)
    pin = owner['fixed_period_plan_ref']
    authority = reference(folder/'owner-scope.json')
    evidence.freeze('period-authority-binding.json', dict(task_id=task['run_id'], lane=task['lane'],
                    prior_period_plan_ref=pin, authorization_ref=authority, cutoff=owner['cutoff']))
    period = read_json(previous/'period-plan-fixed.json')
    period.update(strategy_ids=sorted(candidates), study_frozen_at=frozen, inherited_period_plan_ref=pin,
                  inheritance_authorization_ref=authority, inheritance_reason='Owner retained eight original horizons and funding.')
    evidence.freeze('period-plan-fixed.json', period)
    _archive_files(ledger.store, [folder/name for name in ('protocol-v1.json','research-plan.md',
                   'definition-v1.json','period-plan-fixed.json','owner-scope.json','period-authority-binding.json',
                   'prior-art-queries.json','task-start.json')])
    print('Declared', task['run_id'], len(roles), reference(path)['sha256'], flush=True)


def bind(ledger, task, folder):
    current = ledger.mandate(ledger.status()['state'])
    proposed = deepcopy(current)
    definition = read_json(folder/'definition-v1.json')
    if current['constraints'] != definition['constraints']:
        raise ValueError('This entry inherits the same frozen universe and constraints')
    provider = read_json(folder/'provider.json')
    proposed['benchmarks'][proposed['target']] = provider
    proposed['fixed_research_horizon'] = read_json(folder/'period-authority-binding.json')
    proposed['current_research_scope_ref'] = reference(folder/'research-plan.md')
    transport = reference(folder/'service-transport-v1.json')
    proposed['efficiency_policy']['service_execution_ref'] = transport
    _signed_service_scope(task, proposed, ledger.workspace)
    revision = dict(mandate=proposed, authorization_ref=reference(folder/'owner-scope.json'),
                    reason='Bind the owner-frozen trend study, original horizons, funded controls and signed service plans.')
    evidence = RunStore(folder)
    evidence.freeze('mandate-service-revision.json', revision)
    if current != proposed:
        ledger.revise(revision)
    actual = session.prepare_session(ledger, resume=True, run_id=task['run_id'])
    state = ledger.status()['state']
    if actual['mandate_sha256'] != state['versions'][state['active_version']]['sha256']:
        raise ValueError('Active study has a different mandate revision')
    period = session.record_period_plan(ledger, plan_ref=session.reference(folder/'period-plan-fixed.json'))
    evidence.freeze('central-transport-and-period.json', dict(active_version=state['active_version'],
                    mandate_sha256=actual['mandate_sha256'], base_provider_sha256=canonical_hash(provider),
                    transport_ref=transport, period_result=period))
    _archive_files(ledger.store, [folder/'mandate-service-revision.json',folder/'central-transport-and-period.json'])
    print('Bound', task['run_id'], state['active_version'], flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('stage', choices=('declare','bind'))
    parser.add_argument('--task-id', required=True)
    args = parser.parse_args()
    ledger = MySQLResearchLedger('trend_following', workspace=WORKSPACE)
    task = session.load_session(ledger, materialize_accounts=False)[0]
    if task['run_id'] != args.task_id or task['status'] != 'active':
        raise ValueError('Select the active central task')
    root = ledger.store.archive_root/'quant_research'/'research'
    folder = root/task['run_id']/f"round{task['round_number']}"
    if args.stage == 'bind':
        bind(ledger, task, folder)
        return
    parent = ledger.store.get('research_session', task['lane']+'/'+task['previous_completed_run_id'])[0]
    previous = root/parent['run_id']/f"round{parent['round_number']}"
    declare(ledger, task, folder, previous, WORKSPACE/'reports'/args.task_id/'protocol.json')


if __name__ == '__main__':
    main()
