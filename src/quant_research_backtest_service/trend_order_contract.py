"""Resolve the financial and transport identities of a registered trend plan."""
from .protocol import digest, require


def financial_execution(plan):
    execution = plan['execution']
    if plan.get('runner') == 'historical':
        source = execution.get('source_execution')
        policy = {'trend_round': 'trend_round_v1', 'trend_stock_round_v1': 'trend_stock_round_v1'}.get(execution.get('formation_contract'))
        require(execution.get('schema') == 'qr-cash-orders-v1' and
                policy is not None and
                digest(execution.get('admission_ref', {}).get('sha256')) and isinstance(source, dict) and
                source.get('schema') == policy and digest(source.get('definition_ref', {}).get('sha256')),
                'trend_order_source_contract_missing')
        return source
    return execution


def strategy_digest(plan):
    return (financial_execution(plan)['definition_ref']['sha256'] if plan.get('runner') == 'historical'
            else plan['definition_sha256'])
