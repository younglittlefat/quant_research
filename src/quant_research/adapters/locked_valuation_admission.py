"""Finite, mandate-bound source extensions; the original valuation model stays fixed."""
import json
from pathlib import Path

import pandas as pd

from .storage import read_json
from ..continuity.contracts import require, verify_ref


def primary_prices(reference, successor, cutoff):
    primary = verify_ref(reference, Path.cwd()).read_text(encoding='utf8')
    body = json.loads(primary.split('=', 1)[1].strip().rstrip(';'))
    require(body.get('code') == 0, 'raw vendor response failed')
    bars = body['data']['nq'+successor]['day']
    selected = [(x[0], float(x[1]), float(x[2])) for x in bars if pd.Timestamp(x[0]) <= pd.Timestamp(cutoff)]
    require(selected and len({x[0] for x in selected}) == len(selected), 'empty or duplicate primary quotes')
    return selected


def validate_extension(body, policy, approved_ref, *, legacy_policy_hashes):
    """The dispatch mandate supplies approval; a source file cannot approve itself.

    This limited extension supports new finite definitions/cohorts and later raw
    marks only. Changed units, cash events, ordinary-holder assumptions or old
    prices require a different reviewed model, and are deliberately rejected.
    """
    require(approved_ref == body['parent_policy_ref'], 'valuation policy is not approved by this mandate')
    require(read_json(verify_ref(approved_ref, Path.cwd())) == policy,
            'valuation policy object differs from its approved bytes')
    parent_ref = policy['previous_policy_ref']
    require(parent_ref['sha256'] in legacy_policy_hashes, 'extension lacks an admitted model ancestor')
    parent = read_json(verify_ref(parent_ref, Path.cwd()))
    fixed = ('schema', 'ordinary_holder_research_premise', 'ordinary_quantity_ratio',
             'cash_entitlement_is_research_premise_not_certification', 'cash_rights',
             'cash_right_policy', 'execution', 'quantity', 'stale_close_policy',
             'original_capital_cny', 'actual_funds_authorized', 'source_PIT_capacity_science_promotion')
    require(all(policy.get(k) == parent.get(k) for k in fixed), 'extension changes the admitted valuation model')
    require(policy['scope']['old_codes'] == parent['scope']['old_codes'] and
            policy['scope']['original_capital_cny'] == parent['scope']['original_capital_cny'],
            'extension changes the rights universe or capital')
    require(pd.Timestamp(policy['cutoff']) >= pd.Timestamp(parent['cutoff']), 'source extension cannot shorten history')
    review = read_json(verify_ref(policy['source_review_ref'], Path.cwd()))
    require(review.get('scope') == 'descriptive_research_only' and
            policy['scope']['definition'] in review.get('definitions', []) and
            set(policy['scope']['cohorts']) <= set(review.get('cohorts', {})) and
            review.get('cutoff') == policy['cutoff'] and review.get('evidence_refs'),
            'source review does not cover this finite definition/cohort/cutoff')
    for ref in review['evidence_refs']:
        verify_ref(ref, Path.cwd())
    require(len(policy['anchors']) == len(parent['anchors']), 'source extension changes anchor count')
    for current, old in zip(policy['anchors'], parent['anchors']):
        require({k:v for k,v in current.items() if k != 'price_ref'} ==
                {k:v for k,v in old.items() if k != 'price_ref'}, 'source extension changes unit/rights anchor')
        before = primary_prices(old['price_ref'], old['successor'], parent['cutoff'])
        after = primary_prices(current['price_ref'], current['successor'], parent['cutoff'])
        require(before == after, 'source extension revises or drops a frozen raw price')

