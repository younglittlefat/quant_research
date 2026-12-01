"""Independently check an issuer-corrected dividend market against its sealed parent."""
from hashlib import sha256
from io import BytesIO

import pandas as pd

from quant_research_backtest_service.protocol import parse_json, require
from .dividend_market_lineage import LEADER_PACKET, LEADER_ZIP, MANIFEST


# Record, ex/payment, gross holder cash, and the implementation notice that declares it.
NOTICES = {
    '002352.SZ': ('20241106', '20241107', 1.40, '338b6f3fe077d74966638cf0caf937e0d5e53aa86d06ed518b23e15c94cdc871'),
    '600938.SH': ('20220714', '20220715', 1.00699, '9680a5c7e0a9403a6a210a669ee9342d35e662dcdd6487c67cfe2b45a94806d2'),
    '601985.SH': ('20241129', '20241202', .02, '815bc49e6884c98feef291f55ab4cfc6c2e6f4fdc8764a829a349ac0fd8c89fb'),
}
RULE = '66205c759b9991547f19a7e34e90dfeaab4cdcc4dbabcea117d64f4036107bd3'
SELECTION = 'd6b04ea0f00760e132c5d2c838f5cdece7498e5e997ec8bb570ccb3e05f79fb1'


def verify_income_changes(old, new):
    income = ['yield_ttm', 'stable_yield', 'paid_years', 'covered']
    pd.testing.assert_frame_equal(old.drop(columns=income), new.drop(columns=income), check_exact=True)
    first_pay = old.ts_code.map({code: terms[1] for code, terms in NOTICES.items()})
    days = pd.to_datetime(old.formation_date).dt.strftime('%Y%m%d')
    protected = first_pay.isna() | days.lt(first_pay.fillna('00000000'))
    pd.testing.assert_frame_equal(old.loc[protected, income], new.loc[protected, income], check_exact=True)
    changed = ~(old[income].eq(new[income]) | (old[income].isna() & new[income].isna())).all(axis=1)
    return old.loc[changed, 'ts_code'].value_counts().to_dict()


def _event(row):
    day = row.get('ex_date')
    return row['ts_code'], pd.Timestamp(day).strftime('%Y%m%d') if day else None


def verify_issuer_members(parent, child, packet):
    old_bytes, new_bytes = parent.read(MANIFEST), child.read(MANIFEST)
    require(sha256(old_bytes).hexdigest() == LEADER_PACKET and sha256(new_bytes).hexdigest() == packet,
            'dividend_issuer_manifest_differs')
    old, new = parse_json(old_bytes), parse_json(new_bytes)
    spec = new['leader_issuer_revision']
    require(spec['parent_zip_sha256'] == LEADER_ZIP and spec['parent_manifest_sha256'] == LEADER_PACKET
            and spec['rule_sha256'] == RULE and spec['monthly_selection_sha256'] == SELECTION, 'dividend_issuer_parent_differs')
    require({k:v for k,v in old.items() if k != 'files'} ==
            {k:v for k,v in new.items() if k not in ('files', 'leader_issuer_revision')}, 'dividend_issuer_metadata_differs')
    prefix = 'input/leader_issuer_revision/'
    added = {prefix + code + '-' + ex + '.pdf': h for code, (_, ex, _, h) in NOTICES.items()}
    added[prefix + 'revision.json'] = RULE
    inherited = set(parent.namelist())
    require(set(child.namelist()) == inherited | added.keys() and len(child.namelist()) == len(inherited) + len(added)
            and set(new['files']) == old['files'].keys() | added.keys(), 'dividend_issuer_members_differ')
    permitted = {'prepared/' + name for name in ('actions.json','issues.json','features.parquet','targets.parquet','coverage.parquet')}
    changed = []
    for name in sorted(inherited - {MANIFEST}):
        source, revised = parent.read(name), child.read(name)
        if name in old['files']:
            require(sha256(source).hexdigest() == old['files'][name] and sha256(revised).hexdigest() == new['files'][name],
                    'dividend_issuer_inherited_hash_differs')
        if source != revised:
            require(name in permitted, 'dividend_issuer_unrelated_member_changed')
            changed.append(name)
    for name, h in added.items():
        require(sha256(child.read(name)).hexdigest() == new['files'][name] == h, 'dividend_issuer_notice_differs')
    dates = {(code, values[1]) for code, values in NOTICES.items()}
    for name in ('actions', 'issues'):
        before, after = (parse_json(z.read(f'prepared/{name}.json')) for z in (parent, child))
        require([r for r in before if _event(r) not in dates] == [r for r in after if _event(r) not in dates],
                'dividend_issuer_other_event_changed')
        affected = [r for r in after if _event(r) in dates]
        if name == 'issues':
            require(not affected, 'dividend_issuer_issue_unresolved')
        else:
            require(len(affected) == 3 and {_event(r) for r in affected} == dates, 'dividend_issuer_duplicate_entitlement')
            for row in affected:
                record, ex, cash, _ = NOTICES[row['ts_code']]
                require(pd.Timestamp(row['record_date']).strftime('%Y%m%d') == record and
                        pd.Timestamp(row['pay_date']).strftime('%Y%m%d') == ex and row['cash_per_share'] == cash
                        and row['share_ratio'] == 0, 'dividend_issuer_entitlement_differs')
    def frames(name):
        return (pd.read_parquet(BytesIO(z.read(f'prepared/{name}.parquet'))) for z in (parent, child))
    changes = verify_income_changes(*frames('features'))
    old_targets, new_targets = frames('targets')
    pd.testing.assert_frame_equal(old_targets[old_targets.role == 'base'].reset_index(drop=True),
                                  new_targets[new_targets.role == 'base'].reset_index(drop=True), check_exact=True)
    return {'parent_zip_sha256': LEADER_ZIP, 'parent_manifest_sha256': LEADER_PACKET,
            'packet_sha256': packet, 'rule_sha256': RULE, 'changed_original_members': changed,
            'changed_income_rows_by_stock': changes, 'monthly_selection_sha256': spec['monthly_selection_sha256']}
