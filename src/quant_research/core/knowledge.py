"""Inspectable retrieval over published decisions, not a second decision authority."""
import re
from .admission import normalized_formula
from .experiment import canonical_hash


GROUPS = {
    'funding': ['funding','duration','rate_elasticity'],
    'liquidity': ['liquidity','creation','redemption','turnover','volume','price_impact','nav_'],
    'valuation': ['valuation','dividend','cash_distribution'],
    'risk_diversification': ['variance','volatility','correlation','hedge','risk_budget','downside'],
    'financial_quality': ['receivables','supplier','customer','productivity','pricing','overhead','minority',
                          'earnings','balance','construction','intangible','capex','inventory','roe','capital_cushion'],
    'macro_transmission': ['inflation','demand','credit','currency','upstream','producer','activity'],
    'price_behavior': ['lottery','overnight','gap','reversal','intraday'],
}


def annotate(decision):
    formula_key = decision.get('formula_key','unclassified')
    key = formula_key.split(':')[1] if ':' in formula_key else formula_key
    mechanisms = [name for name, words in GROUPS.items() if any(word in key for word in words)]
    layers = set()
    for reason in decision.get('failure_reasons', []):
        if any(w in reason for w in ['cost','delay','capacity','execution','sleeve']):layers.add('execution')
        if any(w in reason for w in ['significant','holm','year','recent','split']):layers.add('evidence')
        if any(w in reason for w in ['return','sharpe','volatility','drawdown']):layers.add('portfolio')
        if any(w in reason for w in ['inverse','reverse','random']):layers.add('signal')
    if 'execution' in decision.get('decision',''):layers.add('execution')
    return {'item_id':decision['item_id'],'decision_sha256':canonical_hash(decision),
            'mechanisms':sorted(set([key]+mechanisms)), 'failure_layers':sorted(layers),
            'annotation_basis':'rule-derived labels from formula key and published failed checks; not causal proof',
            'confidence':'historical exploratory evidence; see original judgment',
            'applicability':{'lane':decision['lane'],'source_identities':decision.get('source_identities',{})},
            'reopen_rule':decision.get('reopen_rule'), 'next_test':decision.get('next_step')}


def search_memory(memory, *, query='', mechanism=None, failure_layer=None, lane=None,
                  formula_key=None, formula=None, limit=10):
    rows = []
    terms = re.findall(r'[\w\u4e00-\u9fff]+',query.casefold())
    for decision in memory['decisions']:
        annotation = memory.get('knowledge',{}).get(decision['item_id']) or annotate(decision)
        if annotation['decision_sha256'] != canonical_hash(decision):
            raise ValueError('Knowledge annotation refers to a different decision')
        if lane and decision['lane'] != lane:continue
        if mechanism and mechanism not in annotation['mechanisms']:continue
        if failure_layer and failure_layer not in annotation['failure_layers']:continue
        text = ' '.join(str(decision.get(k,'')) for k in ['item_id','formula','formula_key','expert_judgment','next_step'])
        text += ' '+' '.join(annotation['mechanisms']+annotation['failure_layers'])
        score = sum(term in text.casefold() for term in terms)
        exact = bool((formula_key and formula_key==decision['formula_key']) or
                     (formula and normalized_formula(formula)==normalized_formula(decision['formula'])))
        if terms and not score and not exact:continue
        rows.append({'item_id':decision['item_id'],'lane':decision['lane'],'decision':decision['decision'],
            'match':'exact_definition_requires_reopening' if exact else 'related_evidence_only',
            'score':score,'mechanisms':annotation['mechanisms'],'failure_layers':annotation['failure_layers'],
            'judgment':decision.get('expert_judgment'),'next_test':decision.get('next_step'),
            'evidence':decision['evidence'],'detail':decision.get('detail'),
            'decision_sha256':annotation['decision_sha256'],'deployment_allowed':False})
    return sorted(rows,key=lambda r:(r['match']!='exact_definition_requires_reopening',-r['score'],r['item_id']))[:limit]
