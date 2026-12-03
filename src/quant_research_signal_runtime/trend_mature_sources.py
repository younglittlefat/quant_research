"""The fixed nine macro ETFs plus all 16 early mature domestic industry funds."""

import json

import pandas as pd

from quant_research.continuity.contracts import require


POOL = 'original_nine_plus_early_domestic_industries'
REFERENCES = {'passive25': 'trend_mature_passive25', 'industry10': 'trend_mature_industry10'}
KEYS = {'manifest', 'verification', 'quotes', 'events', 'event_proofs', 'industry_identity',
        'maturity', 'opening_uncertainty'}


def source_refs(runtime, definition):
    ext = runtime.get('mature_sector_extension')
    if definition.get('suite_pool') != POOL:
        require(ext is None, 'unexpected domestic industry source outside its declared pool')
        return {}
    require(isinstance(ext, dict) and set(ext) == KEYS,
            'mature domestic sector extension lacks its fixed source inventory')
    return {'sector_' + k: value for k, value in ext.items()}


def _matches(proof, ref):
    return all(proof.get(k) == ref[k] for k in ('sha256', 'bytes'))


def load_market(runtime, definition, quotes, events, resolve):
    refs = source_refs(runtime, definition)
    proofs = {k: json.loads(resolve(v).read_bytes()) for k, v in refs.items()
              if k not in {'sector_quotes', 'sector_events', 'sector_event_proofs'}}
    manifest, verification = proofs['sector_manifest'], proofs['sector_verification']
    identity, maturity = proofs['sector_industry_identity'], proofs['sector_maturity']
    members = manifest['members']
    require(len(members) == 16 and members == sorted(set(members))
            and definition['symbols'][9:] == members
            and maturity['fixed_sector_etfs'] == members
            and set(members).issubset(maturity['mature']['2019-12-31'])
            and definition['industry_groups'] == identity['grouping']
            and len(identity['grouping']) == 10
            and sorted(s for g in identity['grouping'].values() for s in g) == members,
            'frozen domestic sector group, ordered roster or maturity differs')
    require(_matches(verification['raw_manifest'], refs['sector_manifest'])
            and _matches(verification['quotes'], refs['sector_quotes'])
            and _matches(verification['first_print_limit'], refs['sector_opening_uncertainty'])
            and _matches(verification['registry'], runtime['trend_attribution']['registry_ref'])
            and _matches(manifest['output_refs']['events'], refs['sector_events'])
            and _matches(manifest['output_refs']['event_proofs'], refs['sector_event_proofs']),
            'domestic sector quotes, actions, fixed regimes or opening evidence differ')
    added = pd.read_parquet(resolve(refs['sector_quotes']))
    added['trade_date'] = pd.to_datetime(added.trade_date)
    require(set(added.ts_code) == set(members) and not quotes.ts_code.isin(members).any()
            and not added.duplicated(['ts_code', 'trade_date']).any()
            and added.source_admitted.all() and added.source_checks_passed.all(),
            'domestic sector source contains duplicate, unadmitted or overlapping observations')
    sessions = pd.DatetimeIndex(pd.to_datetime(runtime['dates']))
    financial = added.loc[added.trade_date.ge(sessions[0])]
    require(all(pd.DatetimeIndex(one.trade_date.sort_values()).equals(sessions)
                for _, one in financial.groupby('ts_code')), 'domestic sector funding calendar differs')
    actions = json.loads(resolve(refs['sector_events']).read_bytes())
    originals = json.loads(resolve(refs['sector_event_proofs']).read_bytes())
    require(len(actions) == verification['events']
            and {a['symbol'] for a in actions}.issubset(set(members))
            and {a['source_sha256'] for a in actions} == {p['sha256'] for p in originals},
            'domestic sector action proof inventory differs')
    return pd.concat([quotes, added], ignore_index=True), [*events, *actions]
