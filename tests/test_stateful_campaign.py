"""One synthetic historical campaign exercises stateful input delivery end to end."""
from copy import deepcopy
from pathlib import Path

import numpy as np
import pandas as pd

from quant_research.adapters.storage import file_hash, write_json
from quant_research.continuity import session
from quant_research.continuity.delivery import candidate_identity, SUPPLEMENT_COMPLETION_CONTRACT
from quant_research.continuity.ledger import ResearchLedger
from quant_research.continuity.period_coverage import POLICY, supplement_admission
from quant_research.core.audit import audit_cash_account
from quant_research.core.experiment import Experiment
from quant_research.core.stateful_policy import TracedPolicy, audit_policy_trace
from quant_research.lanes.fire_reference import DailyCarryPolicy, FIREReference
from quant_research.markets.book import CashMarket
from quant_research.markets.cash_account import replay
import quant_research.runner as runner
from test_continuity import setup_case, trial
from test_campaign_delivery import review_all
from test_period_coverage import fixture_plan


class FixturePolicy:
    slot_limit = 1

    def __init__(self, code):
        self.code = code
        self.started = False
        self.expiry = {}

    def requests(self, formation, day, quantities):
        if not self.started:
            self.started = True
            return {self.code: {'target_weight': .125, 'reason': 'entry', 'priority': 0}}
        return {code: {'target_weight': 0., 'reason': 'filled_expiry'}
                for code in quantities if self.expiry.get(code, pd.Timestamp.max) <= day}

    def on_fill(self, code, day, filled, quantity):
        if quantity == 0:
            self.expiry.pop(code, None)
        elif filled > 0:
            self.expiry[code] = day + pd.Timedelta(days=1)


class NativeStatefulFixture:
    account_tables = (*FIREReference.account_tables, 'stateful_requests')
    computation_dependencies = ('markets/cash_account.py', 'markets/book.py', 'core/audit.py',
                                'core/stateful_policy.py', 'continuity/stateful_implementation.py')

    def __init__(self, request):
        frame = pd.read_csv(Path(request['workspace']) / 'prices.csv', index_col=0, parse_dates=True)
        self.lane = request['lane']; self.is_fire = True
        self.initial_cash = request['execution']['initial_cash']
        self.start = request['window']['start']; self.end = request['window']['end']
        self.account_window = dict(request['window']); self.execution_units = 'a_share_board_v1'
        self.sources = {'fixture': file_hash(Path(request['workspace']) / 'prices.csv'), 'stateful_policy': file_hash(__file__)}
        arrays = {name: frame.to_numpy().copy() for name in ['open', 'close', 'pre_close']}
        arrays.update(volume=frame.to_numpy()*0+1e8, adv20=frame.to_numpy()*0+1e12,
                      up_limit=frame.to_numpy()*1.1, down_limit=frame.to_numpy()*.9)
        self.market = CashMarket(frame.index, list(frame), set(frame), arrays, [], [], set(), {}, {})
        self.session = {'start': self.start, 'end': self.end, 'fixture': 'stateful and actual static Base'}

    @property
    def evaluation_sessions(self):
        return self.market.calendar[(self.market.calendar >= self.start) & (self.market.calendar <= self.end)]

    def base_targets(self):
        prior = self.market.calendar[0]
        t = pd.DataFrame({'formation_date': [prior], 'ts_code': ['600003.SH'], 'target_weight': [.7]})
        return t, {'decisions': pd.DatetimeIndex([prior]), 'receipt': pd.DataFrame({'source_qualified': [1]})}

    def targets(self, key, direction):
        code = {1: '600001.SH', 0: '600002.SH', -1: '600003.SH'}[direction]
        prior = self.market.prior_session(self.evaluation_sessions[0])
        known = self.market.calendar[0]
        inputs = pd.DataFrame({'formation_date': [known], 'ts_code': [code], 'available_at': [known], 'score': [1.]})
        decisions = pd.DatetimeIndex([prior]).append(self.evaluation_sessions[:-1])
        return inputs, {'input_kind': 'stateful_slot_requests_v1', 'decisions': decisions,
            'receipt': pd.DataFrame({'formation_date': decisions, 'source_qualified': 1}),
            'implementation': {'version': 3, 'policy_kind': 'stateful_slot_requests_v1', 'signal_start': str(prior.date()),
                'required_instruments': [], 'participation': {}, 'policy_source_sha256': file_hash(__file__),
                'allowed_instruments': list(self.market.codes), 'slot_limit': 1, 'entry_weight': .125}}

    def preflight(self, targets, details):
        return {'status': 'passed', 'scope': 'Synthetic fixed-source fixture only.'}

    def audit(self, tables, inputs, cost=1.):
        audit = audit_cash_account(tables, initial_cash=self.initial_cash, execution_units=self.execution_units)
        if 'target_weight' not in inputs:
            p = FixturePolicy(inputs.ts_code.iloc[0])
            # Scenarios are taken from the immutable native account, including
            # the actual formation clock and posted withdrawal table.
            first = pd.Timestamp(tables['daily_equity'].trade_date.iloc[0])
            source = pd.Timestamp(tables['stateful_requests'].formation.iloc[0])
            delay = self.market.day_index[first] - self.market.day_index[source]
            receipt = audit_policy_trace(tables, p, self.market, delay=delay,
                                         withdrawal=bool(tables['daily_equity'].withdrawal_cny.sum()))
            audit['stateful_policy'] = {**receipt, 'policy_source_sha256': self.sources['stateful_policy']}
        return audit

    def replay(self, inputs, details, *, cost, delay, withdrawal, account_id):
        stateful = 'target_weight' not in inputs
        p = TracedPolicy(FixturePolicy(inputs.ts_code.iloc[0])) if stateful else DailyCarryPolicy(inputs)
        tables = replay(self.market, p, initial_cash=self.initial_cash, start=self.start, end=self.end,
                        cost_multiple=cost, delay=delay, withdrawal=withdrawal, execution_units=self.execution_units)
        tables.update(frozen_targets=inputs, formation_receipt=details['receipt'],
                      stateful_requests=p.frame() if stateful else TracedPolicy(FixturePolicy('unused')).frame())
        for table in tables.values():
            if isinstance(table, pd.DataFrame) and not len(table.columns): table.columns = pd.Index([], dtype=object)
        return tables, self.audit(tables, inputs, cost)


def prepare_fixture(request):
    adapter = NativeStatefulFixture(request); t, d = adapter.base_targets()
    return {'adapter': adapter, 'targets': t, 'details': d, 'sessions': adapter.evaluation_sessions}


def test_historical_stateful_campaign_retains_native_accounts_reviews_and_missing_periods(tmp_path, monkeypatch):
    _, mandate, dates = setup_case(tmp_path, start='2020-01-02', periods=40)
    m = deepcopy(mandate); m['lane'] = 'bank_fire_cashflow'; m.pop('qualification', None)
    days = pd.bdate_range('2019-12-30', dates['end'])
    codes = ['600001.SH', '600002.SH', '600003.SH']
    pd.DataFrame({c: 10.+np.arange(len(days))*(i+1)*.002 for i,c in enumerate(codes)}, index=days).to_csv(tmp_path/'prices.csv')
    ref = session.reference
    provider = {'entrypoint': ref(Path(__file__)), 'function': 'prepare_fixture', 'dependencies': [],
                'config': {}, 'reference_refs': [ref(tmp_path/'prices.csv')]}
    m['benchmarks'] = {'research_champion': provider}; m['execution']['initial_cash'] = 1_000_000.
    m['constraints'].update(assets=codes, holding_sessions=[1,252])
    ledger = ResearchLedger(tmp_path/'stateful.sqlite', workspace=tmp_path); ledger.create(m)
    session.prepare_session(ledger, run_id='stateful-history', scope='historical_diagnostic')
    design = trial(ledger, dates)['experiment']; design.update(lane=m['lane'], item_id='FIRE-STATEFUL-FIXTURE',
        formula_key='bank_fire_cashflow:stateful_fixture', holding_sessions=1)
    request = {'lane': m['lane'], 'execution': m['execution'], 'workspace': str(tmp_path), 'window': dates}
    adapter = NativeStatefulFixture(request); adapter.keys = ['policy']; adapter.specs = [Experiment(**design)]
    design = adapter.specs[0].to_dict()
    cid = candidate_identity(design)
    plan, _, _ = fixture_plan(tmp_path, pd.Timestamp.now(tz='Asia/Shanghai').isoformat())
    write_json(tmp_path/'inventory.json', {'schema': 'historical_strategy_inventory_v1', 'lane': m['lane'],
                                         'strategies': [{'candidate_id': cid, 'experiment': design}]})
    plan.update(lane=m['lane'], strategy_ids=[cid], historical_inventory_ref=ref(tmp_path/'inventory.json'))
    write_json(tmp_path/'period-plan.json', plan)
    body, path, rev = session.load_session(ledger)
    body.update(scope='historical_supplement', period_coverage_policy=POLICY,
                completion_contract=SUPPLEMENT_COMPLETION_CONTRACT, period_plan_ref=ref(tmp_path/'period-plan.json'))
    session._save(ledger, body, path, expected=rev)
    import quant_research.continuity.campaign_delivery as binding
    original_binding = binding.contract_binding
    monkeypatch.setattr(binding, 'contract_binding', lambda *a, **kw: {**original_binding(*a, **kw), 'implementation_checks': True})
    admission = supplement_admission([design], body, tmp_path)
    result = runner.run_campaign(adapter, tmp_path/'stateful-campaign', _ledger=ledger,
        comparison_protocol='descriptive_comparison_v1', _historical_admission=admission)[0]
    assert not result['deployment_allowed']
    assert result['qualification']['target_interventions_status'] == 'unavailable_for_stateful_source_inputs'
    assert not result['qualification']['target_interventions_passed']
    assert len(result['accounts']) == 11 and len(result['base_accounts']) == 5
    progress = review_all(ledger)
    assert (progress['N'], progress['M'], progress['R']) == (1,1,1)
    assert not progress['period_coverage_ready'] and not progress['ready']
