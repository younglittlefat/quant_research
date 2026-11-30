"""Transactional lane state, trial/exposure ledger and fenced single-owner leases.

SQLite is local coordination, not a security boundary against its file owner.
Events contain recoverable state deltas; the database is the only authority.
"""
from contextlib import contextmanager
from contextvars import ContextVar
from copy import deepcopy
from datetime import timedelta, datetime
import hashlib
import json
from pathlib import Path
import re
import sqlite3
import uuid

from .contracts import (BudgetExhausted, budget_require, environment_identity, memory, number, overlaps, require, required, runtime_identity,
                        utcnow, validate_mandate, verify_provider, verify_ref, window)
from ..core.admission import normalized_formula
from ..core.experiment import Experiment, canonical_hash
from ..core.knowledge import search_memory
from .workflow import (STAGES, classify, counts, evidence_status, persistent_value,
                       reflection_pending, validate_selection, validate_reflection)
from .workflow import validate_historical_validation, validate_legacy_capital_validation


_verified_read_scope = ContextVar('verified_ledger_read_scope', default=None)


def _json_chunks(value, *, sort_keys=False):
    # The C encoder returns pieces. Joining them first widens the whole
    # historical JSON string to its largest Unicode character before UTF-8 encoding.
    return json.JSONEncoder(sort_keys=sort_keys, ensure_ascii=False, allow_nan=False,
                            separators=(',', ':')).iterencode(value, _one_shot=True)


def _event_hash(event):
    digest = hashlib.sha256()
    for chunk in _json_chunks(event, sort_keys=True):
        digest.update(chunk.encode('utf-8'))
    return digest.hexdigest()


@contextmanager
def reuse_verified_ledger_reads():
    """Reuse one decoded chain only after reading every identical raw row again.

    This opt-in scope retains at most one chain. Reads still enter their normal
    backing-store transaction. A supporting store freshly fingerprints every
    event body, sequence and digest in the database; other stores fetch all raw
    rows. Any changed fingerprint or raw row triggers original full validation.
    Every returned state has independent ownership.
    The snapshot contains only JSON values already decoded from that chain;
    parsing its private JSON copy preserves independent ownership without the
    costly recursive Python deepcopy of the complete historical state.
    No account, audit receipt, authorization decision or database head is cached.
    """
    current = _verified_read_scope.get()
    token = _verified_read_scope.set(current if current is not None else [None])
    try:
        yield
    finally:
        _verified_read_scope.reset(token)


def _diff(before, after, path=()):
    if isinstance(before, dict) and isinstance(after, dict):
        changes = []
        for key in sorted(before.keys()-after.keys()): changes.append({'path':[*path,key], 'delete':True})
        for key,value in after.items():
            changes.extend(_diff(before.get(key), value, (*path,key)))
        return changes
    if before == after: return []
    if isinstance(before, list) and isinstance(after, list) and after[:len(before)] == before:
        return [{'path':list(path),'extend':after[len(before):]}]
    return [{'path':list(path),'value':after}]


def _apply(state, changes):
    """Consume the exclusively owned values decoded by ``_read``.

    Each event is freshly decoded and its complete hash is checked before this
    call. Neither the decoded event nor its changes escape ``_read``; adopting
    these values cannot share state with another read or the persisted bytes.
    """
    for change in changes:
        if not change['path']:
            state = change['value']; continue
        parent = state
        for key in change['path'][:-1]: parent = parent[key]
        key = change['path'][-1]
        if change.get('delete'): del parent[key]
        elif 'extend' in change: parent[key].extend(change['extend'])
        else: parent[key] = change['value']
    return state


class ResearchLedger:
    def __init__(self, path, *, workspace='.'):
        self.path = Path(path).resolve()
        self.workspace = Path(workspace).resolve()

    @contextmanager
    def _transaction(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        con = sqlite3.connect(self.path, timeout=5)
        try:
            con.execute('PRAGMA synchronous=FULL')
            con.execute('BEGIN IMMEDIATE')
            con.execute('CREATE TABLE IF NOT EXISTS events (seq INTEGER PRIMARY KEY, body TEXT NOT NULL, sha256 TEXT NOT NULL)')
            yield con
            con.commit()
        except BaseException:
            con.rollback()
            raise
        finally:
            con.close()

    def _rows(self, con):
        return con.execute('SELECT seq,body,sha256 FROM events ORDER BY seq')

    def _row_signatures(self, con):
        # SQLite fixtures and other stores retain full fresh row comparisons.
        return None

    def _insert(self, con, seq, body, digest):
        con.execute('INSERT INTO events VALUES (?,?,?)', (seq, body, digest))

    def _memory(self):
        from ..adapters.central import published_memory
        return published_memory(offline=True)

    def _read(self, con):
        scope = _verified_read_scope.get()
        signatures = self._row_signatures(con) if scope is not None else None
        key = None
        if signatures is not None:
            signatures = tuple(tuple(row) for row in signatures)
            key = ('fresh_body_sha256', signatures)
            cached = scope[0]
            if cached is not None and key == cached[0]:
                return json.loads(cached[1]), cached[2], cached[3]
        rows = self._rows(con)
        if scope is not None:
            if signatures is None:
                rows = tuple(tuple(row) for row in rows)
                key = ('fresh_raw_rows', rows)
            cached = scope[0]
            if cached is not None and key == cached[0]:
                return json.loads(cached[1]), cached[2], cached[3]
            # Release an obsolete projection before rebuilding or raising.
            scope[0] = None
            del cached
        previous = None; state = None; seq = 0
        actual = []
        try:
            for seq, body, digest in rows:
                if signatures is not None:
                    actual.append((seq, digest, hashlib.sha256(body.encode('utf-8')).hexdigest()))
                event = json.loads(body)
                require(_event_hash(event) == digest and event['previous'] == previous, 'ledger chain changed', sequence=seq)
                require(event['sequence'] == seq, 'ledger sequence changed')
                previous, state = digest, _apply(state, event['changes'])
        finally:
            if hasattr(rows, 'close'):
                rows.close()
        if scope is not None:
            if signatures is not None:
                require(tuple(actual) == signatures, 'ledger row fingerprint differs from fetched body')
            scope[0] = (key, b''.join(chunk.encode('utf-8') for chunk in _json_chunks(state)), previous, seq)
        return state, previous, seq

    def _save(self, con, state, operation, payload, previous, seq, before=None, *, changes=None):
        event = {'sequence': seq+1, 'at': utcnow().isoformat(), 'operation': operation,
                 'payload': payload, 'changes': _diff(before,state) if changes is None else changes,
                 'previous': previous}
        digest = canonical_hash(event)
        self._insert(con, seq+1, json.dumps(event, ensure_ascii=False, allow_nan=False), digest)
        return {'sequence': seq+1, 'sha256': digest, 'state': deepcopy(state)}

    def create(self, mandate):
        validate_mandate(mandate, self.workspace)
        if mandate['purpose'] == 'research':
            require(getattr(self, 'central_lane', None) == mandate['lane'], 'real research requires the shared MySQL lane ledger')
        from ..lanes.adapters import designs_for
        historical = [d for d in self._memory()['decisions'] if d['lane'] == mandate['lane']]
        with self._transaction() as con:
            state, prev, seq = self._read(con)
            require(state is None, 'lane ledger already exists; revise in place')
            # All prior time is conservatively marked seen. V1 never grants a new
            # historical holdout certificate from an agent's assertion.
            state = {'schema': 1, 'lane': mandate['lane'], 'mode': 'broad_search', 'next_reason': mandate['objective'],
                'versions': [self._version(mandate)], 'active_version': 0, 'directions': {}, 'trials': {},
                'last_round': max(e.round_number for e in designs_for(mandate['lane'])), 'rounds': {},
                'legacy_decisions': historical, 'history_complete': False, 'external_trials': {},
                'history_note': mandate['history_note'], 'exposures': [{'start': '0001-01-01', 'end': utcnow().date().isoformat(),
                    'reason': 'conservative imported history; unrecorded legacy attempts unknown'}],
                'used': dict.fromkeys(['trials', 'attempts', 'seconds', 'data_calls', 'storage_bytes'], 0),
                'confirmations': 0, 'lease': None, 'notifications': []}
            return self._save(con, state, 'create', {'mandate_hash': canonical_hash(mandate)}, prev, seq)

    def _version(self, mandate):
        return {'mandate': deepcopy(mandate), 'sha256': canonical_hash(mandate),
                'runtime': runtime_identity(), 'environment':environment_identity(), 'registered_at': utcnow().isoformat()}

    def _change(self, operation, payload, action):
        exhausted = None
        with self._transaction() as con:
            state, prev, seq = self._read(con)
            require(state is not None, 'create the lane ledger first')
            original = deepcopy(state)
            try:
                result = action(state)
            except BudgetExhausted as exc:
                exhausted = exc; state = deepcopy(original)
                state['mode'] = 'paused'; state['next_reason'] = str(exc)
                state['resume_condition'] = 'review the exhausted budget; do not reset trial or exposure history'
                state['notifications'].append({'mode':'paused','reason':str(exc),'at':utcnow().isoformat()})
                result = None
            changes = _diff(original, state)
            # Release the full before image before copying the independent receipt.
            del original
            receipt = self._save(con, state, operation, payload, prev, seq, changes=changes)
            receipt['result'] = result
        if exhausted: raise exhausted
        return receipt

    def status(self):
        require(getattr(self, 'central_lane', None) is not None or self.path.is_file(), 'lane ledger does not exist')
        with self._transaction() as con:
            state, head, seq = self._read(con)
        require(state is not None, 'empty lane ledger')
        return {'sequence': seq, 'sha256': head, 'state': state}

    def reserve_round(self, round_key):
        """Allocate once per research task in the existing lane transaction."""
        require(isinstance(round_key, str) and bool(re.fullmatch(r'task:[A-Za-z0-9_-]{1,100}', round_key)),
                'invalid research round key')
        def change(s):
            require(s['lease'] is None, 'cannot allocate a round during execution')
            if round_key not in s['rounds']:
                require(not any(t['status'] in ('planned', 'retryable', 'running') for t in s['trials'].values()),
                        'resolve pending trials before allocating a new round')
                s['last_round'] += 1
                s['rounds'][round_key] = s['last_round']
            return {'round_key': round_key, 'round_number': s['rounds'][round_key]}
        return self._change('reserve_round', {'round_key': round_key}, change)['result']

    @staticmethod
    def mandate(state):
        return state['versions'][state['active_version']]['mandate']

    def revise(self, payload):
        required(payload, ['mandate', 'reason', 'authorization_ref'])
        verify_ref(payload['authorization_ref'], self.workspace)
        validate_mandate(payload['mandate'], self.workspace)
        def change(s):
            require(s['lease'] is None and not any(t['status'] in ['planned', 'retryable', 'running'] for t in s['trials'].values()), 'resolve pending trials before mandate revision')
            require(payload['mandate']['lane'] == s['lane'], 'cannot change lane in a ledger')
            require(payload['mandate']['purpose'] == self.mandate(s)['purpose'], 'cannot turn fixture into research')
            require(payload['mandate']['statistics'] == self.mandate(s)['statistics'], 'confirmation budget and statistical plan cannot reset in a revision')
            s['versions'].append(self._version(payload['mandate'])); s['active_version'] += 1
            for d in s['directions'].values():
                if d['status'] in ['active', 'proposed', 'converged_positive']: d['status'] = 'prior_mandate'
            s['mode'] = 'broad_search'; s['next_reason'] = payload['reason']
        return self._change('revise', payload, change)

    def direction(self, payload):
        required(payload, ['direction_id', 'mechanism', 'difference', 'scope', 'data_status',
                           'first_falsifier', 'priority_reason', 'memory_query', 'memory_application'])
        require(payload['data_status'] in ['available', 'backfillable', 'unavailable'], 'unknown data readiness')
        def change(s):
            from .session import require_session
            require_session(self, s, payload=payload)
            require(s['mode'] not in ['closed', 'review_ready', 'fixture_passed'], 'research is terminal')
            if self.mandate(s).get('efficiency_policy', {}).get('require_feasibility'):
                from ..adapters.admission import assess_feasibility
                assessed = assess_feasibility(payload.get('feasibility', {}), workspace=self.workspace)
                require(assessed['decision'] != 'stop', 'stopped feasibility cannot open a direction')
            require(payload['direction_id'] not in s['directions'], 'direction exists; converge or introduce an explicit new direction')
            scope = payload['scope']; bounds = self.mandate(s)['constraints']
            required(scope, ['assets', 'holding_sessions', 'max_gross', 'tushare_points'])
            require(bool(scope['assets']) and set(scope['assets']) <= set(bounds['assets']), 'assets leave lane scope')
            require(bounds['holding_sessions'][0] <= scope['holding_sessions'] <= bounds['holding_sessions'][1], 'holding period leaves lane scope')
            require(number(scope['max_gross']) and scope['max_gross'] <= bounds['max_gross'], 'risk leaves lane scope')
            require(number(scope['tushare_points']) and scope['tushare_points'] <= bounds['tushare_points'], 'data permission leaves lane scope')
            if any(normalized_formula(d['mechanism']) == normalized_formula(payload['mechanism']) for d in s['directions'].values()):
                reopening = payload.get('reopening', {})
                require(reopening.get('reason') and reopening.get('evidence_refs'), 'same mechanism requires explicit convergence/reopening, not a renamed direction')
                for ref in reopening['evidence_refs']: verify_ref(ref, self.workspace)
            recalled = search_memory(self._memory(), query=payload['memory_query'], limit=8)
            local = [{'trial_id': k, 'direction_id': t['direction_id'], 'plan_hash':t['plan_hash'],
                      'outcome': {'status':t.get('outcome',{}).get('status')},
                      'reflection': t.get('reflection')} for k, t in s['trials'].items() if t.get('reflection')][-20:]
            s['directions'][payload['direction_id']] = {**deepcopy(payload), 'status': 'proposed',
                'memory_recalled': recalled, 'local_lessons': local, 'version': s['active_version']}
        return self._change('direction', payload, change)

    def decide(self, payload):
        required(payload, ['mode', 'reason', 'next_action'])
        mode = payload['mode']
        require(mode in ['broad_search', 'focused', 'waiting_data', 'waiting_observation', 'paused', 'closed'], 'mode must follow evidence; evaluation owns review_ready')
        def change(s):
            require(s['lease'] is None, 'cannot change direction during execution')
            require(not any(t['status'] in ['planned', 'retryable'] for t in s['trials'].values()), 'finish or abandon pending trial first')
            if mode == 'focused':
                direction = s['directions'][payload['direction_id']]
                resume = s['mode'] in ['paused','waiting_data','waiting_observation'] and direction['status'] == 'active'
                require(not any(d['status'] == 'active' for k,d in s['directions'].items() if k != payload['direction_id']), 'converge the active direction before selecting another')
                require((direction['status'] == 'proposed' or resume) and direction['data_status'] != 'unavailable', 'direction not selectable')
                direction['status'] = 'active'; s['current_direction'] = payload['direction_id']
            if mode in ['waiting_data', 'waiting_observation', 'paused', 'closed']:
                required(payload, ['resume_condition'])
            s['mode'] = mode; s['next_reason'] = payload['reason']; s['next_action'] = payload['next_action']
            s['resume_condition'] = payload.get('resume_condition')
            s['notifications'].append({'mode': mode, 'reason': payload['reason'], 'at': utcnow().isoformat()})
        return self._change('decide', payload, change)

    def converge(self, payload):
        required(payload, ['direction_id', 'verdict', 'reason', 'failure_boundary', 'reopen_condition', 'next_action'])
        require(payload['verdict'] in ['positive', 'negative', 'inconclusive'], 'invalid convergence')
        def change(s):
            require(s['lease'] is None, 'cannot converge a running trial')
            d = s['directions'][payload['direction_id']]
            trials = [t for t in s['trials'].values() if t['direction_id'] == payload['direction_id']]
            require(trials and all(t['status'] in ['completed', 'abandoned', 'blocked'] for t in trials), 'convergence needs resolved evidence')
            require(any(t.get('reflection') and not t['reflection'].get('pending') for t in trials), 'convergence needs a recorded explanation')
            if payload['verdict'] == 'positive':
                trial = s['trials'].get(payload.get('candidate_trial'))
                require(trial is not None and trial['direction_id'] == payload['direction_id'] and trial.get('outcome', {}).get('status') == 'promising', 'positive convergence needs a qualified exploratory candidate')
                d['frozen_candidate'] = payload['candidate_trial']; s['mode'] = 'confirming'
            elif payload['verdict'] == 'inconclusive':
                insufficient = ['insufficient_effective_sample', 'inconclusive', 'blocked_qualification', 'infrastructure_failure']
                require(any(t.get('outcome', {}).get('status') in insufficient or
                            t.get('outcome', {}).get('finding', {}).get('status') in insufficient for t in trials),
                        'inconclusive convergence needs an explicit evidence insufficiency')
                s['mode'] = 'broad_search'
            else:
                require(any(t.get('outcome', {}).get('status') == 'not_better' or
                            (t.get('outcome', {}).get('status') == 'diagnostic' and
                             t.get('stage') in [None, 'development'] and
                             t.get('outcome', {}).get('finding', {}).get('status') not in
                             ['insufficient_effective_sample', 'inconclusive', 'blocked_qualification', 'infrastructure_failure'])
                            for t in trials), 'data/execution/sample failures are not negative strategy evidence')
                s['mode'] = 'broad_search'
            d['status'] = 'converged_'+payload['verdict']; d['convergence'] = deepcopy(payload)
            s['next_reason'] = payload['reason']; s['next_action'] = payload['next_action']
        return self._change('converge', payload, change)

    def plan(self, payload):
        required(payload, ['trial_id', 'direction_id', 'kind', 'window', 'expected', 'falsifier', 'resources', 'memory_application'])
        require(re.fullmatch(r'[A-Za-z0-9_-]{1,80}', payload['trial_id']) is not None, 'unsafe trial id')
        require(payload['kind'] in ['diagnostic', 'replay', 'confirmation'], 'unknown trial kind')
        start, end = window(payload['window'])
        def change(s):
            require(s['mode'] in ['focused', 'confirming'], 'select a direction before planning')
            require(payload['trial_id'] not in s['trials'], 'trial exists; retries retain its identity')
            require(not any(t['status'] in ['planned', 'retryable', 'running'] for t in s['trials'].values()), 'single-agent protocol has one unresolved trial')
            require(not any(reflection_pending(t) for t in s['trials'].values()), 'record the previous economic reflection before planning')
            m = self.mandate(s); d = s['directions'][payload['direction_id']]
            if m.get('efficiency_policy', {}).get('require_feasibility'):
                from ..adapters.admission import assess_feasibility
                assessed = assess_feasibility(payload.get('feasibility', d.get('feasibility', {})), workspace=self.workspace)
                require(assessed['decision'] != 'stop', 'stopped feasibility cannot schedule work')
                if payload.get('stage') not in ['source_check', 'base_reconciliation', 'recovery_acceptance']:
                    require(assessed['decision'] == 'proceed_historical', 'probe-only inputs cannot run candidate research')
            classified = classify(payload, m)
            stage = classified['stage']
            from .session import require_session
            task = require_session(self, s, payload=payload if STAGES[stage] == 'research' else None,
                                   batch=STAGES[stage] == 'research')
            if m['purpose'] == 'research' and STAGES[stage] == 'research':
                require(payload.get('selection_card', {}).get('classification') not in ('unknown', 'duplicate'),
                        'unknown or duplicate mechanism cannot enter a new economic plan')
            self._preflight(s)
            allocation = m.get('plan_allocation')
            if allocation is not None:
                used = counts(s)['plan_classes']
                # Unknown legacy consumption is charged conservatively to both
                # sublimits. Introducing allocations never refunds old plans.
                bucket = STAGES[stage]
                budget_require(used.get(bucket, 0) + used.get('legacy_unclassified', 0) < allocation[bucket], bucket+' plans')
            if STAGES[stage] == 'research' and m['purpose'] == 'research':
                validate_selection(payload.get('selection_card', {}), self.workspace)
                require(payload['selection_card']['effect_threshold'] == m['criteria']['min_annual_return_gap'],
                        'selection effect threshold differs from frozen mandate')
                require(isinstance(payload.get('controls'), dict) and payload['controls'], 'research needs frozen matched control providers')
                for control in payload['controls'].values(): verify_provider(control, self.workspace)
            require(d['status'] == ('converged_positive' if payload['kind'] == 'confirmation' else 'active'), 'direction is not in the required phase')
            budget_require(m['budget']['trials'] is None or s['used']['trials'] < m['budget']['trials'], 'trials')
            for k in ['seconds', 'data_calls', 'storage_bytes']:
                require(number(payload['resources'].get(k)), 'invalid reservation', resource=k)
                budget_require(m['budget'][k] is None or s['used'][k]+payload['resources'][k] <= m['budget'][k], k)
            require(payload['resources']['seconds'] > 0, 'execution needs a positive time reservation')
            require(set(payload['resources']) == {'seconds','data_calls','storage_bytes'}, 'unknown reserved resource')
            repair = s['trials'].get(payload.get('repair_of'))
            if payload.get('repair_of'):
                require(repair is not None and repair['status'] in ['blocked','abandoned'] and
                        repair.get('outcome',{}).get('status') == 'infrastructure_failure', 'repair must name an infrastructure failure, not a rejected strategy')
                require(payload.get('repair_reason') and payload.get('repair_refs'), 'repair needs a reason and evidence')
                for ref in payload['repair_refs']: verify_ref(ref, self.workspace)
            validation = validate_historical_validation(payload, s, m, self.workspace)
            validate_legacy_capital_validation(payload,s,m,self.workspace)
            if payload['kind'] != 'diagnostic' or stage in ['development', 'historical_validation','capital_validation']:
                required(payload, ['experiment', 'candidate', 'data_refs'])
                require(payload['data_refs'] or payload['kind'] == 'confirmation', 'research needs frozen input evidence')
                for ref in payload['data_refs']: verify_ref(ref, self.workspace)
                verify_provider(payload['candidate'], self.workspace)
                spec = Experiment(**payload['experiment'])
                require(spec.lane == s['lane'] and spec.holding_sessions == d['scope']['holding_sessions'], 'experiment differs from lane direction')
                if payload['kind'] == 'confirmation':
                    require(not payload['data_refs'], 'future confirmation binds its data contract now; seal actual data after the window')
                    verify_ref(payload['data_contract_ref'], self.workspace)
                    parent = s['trials'][d['frozen_candidate']]
                    require(payload['candidate'] == parent['candidate'], 'confirmation strategy/config changed')
                    require(parent['version'] == s['active_version'], 'Base or gate changed since candidate freeze')
                    ignored = {'item_id', 'round_number', 'evidence_stage'}
                    require({k:v for k,v in payload['experiment'].items() if k not in ignored} ==
                            {k:v for k,v in parent['experiment'].items() if k not in ignored}, 'confirmation hypothesis changed')
                    require(spec.evidence_stage == 'confirmatory', 'confirmation must declare its evidence stage')
                    require(start > utcnow().date(), 'confirmation requires a future window registered before observation')
                    require(not any(overlaps(payload['window'], w) for w in s['exposures']), 'confirmation overlaps exposed/reserved data')
                    budget_require(s['confirmations'] < m['statistics']['max_confirmations'], 'confirmations')
                    s['confirmations'] += 1
                else:
                    require(end <= utcnow().date(), 'exploration cannot inspect future data')
                    require(spec.evidence_stage == 'exploratory', 'exploration cannot claim confirmation')
                    require(not any(t['kind'] == 'confirmation' and overlaps(t['window'], payload['window']) for t in s['trials'].values()), 'exploration touches a reserved confirmation window')
                    duplicate = any(t.get('candidate') == payload['candidate'] and t.get('window') == payload['window'] for t in s['trials'].values())
                    require(not duplicate or repair is not None or validation is not None, 'duplicate strategy/sample; use retry or explain a new mechanism')
                    for old in s['trials'].values():
                        e = old.get('experiment')
                        if e is not None:
                            same = e['formula_key'] == spec.formula_key or normalized_formula(e['formula']) == normalized_formula(spec.formula)
                            repair_chain = repair is not None and old.get('outcome',{}).get('status') == 'infrastructure_failure'
                            validation_chain = validation is not None and e == validation['experiment']
                            require(not same or repair_chain or validation_chain, 'local formula already tried; use its frozen confirmation or a materially new hypothesis')
                    for old in s['external_trials'].values():
                        require(old['formula_key'] != spec.formula_key and normalized_formula(old['formula']) != normalized_formula(spec.formula), 'external formula already observed; propose a new hypothesis')
                    for old in s['legacy_decisions']:
                        same = old['formula_key'] == spec.formula_key or normalized_formula(old['formula']) == normalized_formula(spec.formula)
                        require(not same or payload.get('reopening'), 'published definition requires reopening evidence')
                round_key = repair.get('round_key', repair['trial_id']) if repair is not None else payload.get('round_key', payload['trial_id'])
                if validation is not None:
                    round_keys = [k for k,v in s['rounds'].items() if v == validation['experiment']['round_number']]
                    require(len(round_keys) == 1, 'validation parent round is ambiguous')
                    round_key = round_keys[0]
                elif repair is None and task and task.get('round_key'):
                    require(payload.get('round_key', task['round_key']) == task['round_key'],
                            'trial round key differs from research task')
                    round_key = task['round_key']
                    require(s['rounds'].get(round_key) == task.get('round_number'),
                            'research task round allocation missing or changed; continue the task')
                if round_key not in s['rounds']:
                    s['last_round'] += 1; s['rounds'][round_key] = s['last_round']
                require(spec.round_number == s['rounds'][round_key], 'round must inherit ledger numbering', expected=s['rounds'][round_key])
            else:
                required(payload, ['diagnostic_question'])
                require(end <= utcnow().date(), 'diagnostic cannot inspect future data')
                require(not any(t['kind'] == 'confirmation' and overlaps(t['window'], payload['window']) for t in s['trials'].values()), 'diagnostic touches reserved confirmation data')
            for c in payload.get('prediction_criteria', []):
                require(c['metric'] in ['annual_return_gap','volatility_increment','drawdown_increment'] and
                        c['operator'] in ['>=','<=','=='] and isinstance(c['threshold'], (int,float)), 'invalid numeric prediction')
            s['used']['trials'] += 1
            s['exposures'].append({**payload['window'], 'reason': 'planned '+payload['kind'], 'trial_id': payload['trial_id']})
            trial = {**deepcopy(payload), 'version': s['active_version'], 'status': 'planned', 'attempts': [], 'planned_at': utcnow().isoformat()}
            if payload.get('experiment'):
                trial['round_key'] = round_key
            trial['stage'] = stage
            trial['plan_hash'] = canonical_hash(trial)
            s['trials'][payload['trial_id']] = trial
            if payload['kind'] == 'confirmation':
                s['mode'] = 'waiting_observation'; s['next_reason'] = 'frozen confirmation awaits window end and sealed data'
        return self._change('plan', payload, change)

    def _preflight(self, state):
        version = state['versions'][state['active_version']]
        current = runtime_identity()
        differences = sorted(k for k in set(current) | set(version['runtime'])
                             if current.get(k) != version['runtime'].get(k))
        require(not differences, 'frozen evaluator/runtime changed', files=differences)
        require(version['environment'] == environment_identity(), 'frozen execution environment changed')
        for provider in version['mandate']['benchmarks'].values(): verify_provider(provider, self.workspace)
        return {'status': 'passed', 'mandate_sha256': version['sha256'], 'runtime_sha256': canonical_hash(current)}

    def preflight(self):
        return self._preflight(self.status()['state'])

    def claim(self, trial_id, *, owner, lease_seconds=120, publication=False):
        require(owner and number(lease_seconds, minimum=1) and lease_seconds <= 3600, 'invalid lease')
        def change(s):
            now = utcnow(); old = s['lease']
            if old is not None:
                require(datetime.fromisoformat(old['expires_at']) <= now, 'another owner holds the lane')
                abandoned = s['trials'][old['trial_id']]
                # Reservation remains charged when a process dies; do not invent
                # a refund without a durable usage receipt.
                abandoned['attempts'][-1]['status'] = 'lease_expired'
                abandoned['status'] = 'retryable'; s['lease'] = None
            t = s['trials'][trial_id]; m = self.mandate(s)
            from .session import require_session
            require_session(self, s, batch=not publication and STAGES.get(t.get('stage')) == 'research',
                            publication=publication)
            if publication:
                from .publication import anchored
                anchored(self, s, trial_id)
                require(t['status'] in ['retryable', 'blocked'], 'publication needs a resolved or expired attempt')
                if s['mode'] == 'paused':
                    failure = t.get('outcome', {})
                    require(failure.get('kind') in ['implementation', 'transient'] and
                            s['next_reason'] == failure.get('reason'), 'pause is not a recoverable publication failure')
                    require(all(v is None or s['used'][k] <= v for k,v in m['budget'].items()), 'publication cannot bypass exhausted resources')
                    s['mode'] = 'confirming' if t['kind'] == 'confirmation' else 'focused'
                t['status'] = 'retryable'
            require(s['mode'] not in ['paused','closed','review_ready','fixture_passed'], 'research is paused or terminal')
            require(t['version'] == s['active_version'], 'trial belongs to a different mandate')
            require(t['status'] in ['planned', 'retryable'], 'trial is not claimable')
            require(s['versions'][t['version']]['runtime'] == runtime_identity(), 'frozen evaluator/runtime changed')
            require(s['versions'][t['version']]['environment'] == environment_identity(), 'frozen execution environment changed')
            if t['kind'] == 'confirmation':
                require(utcnow().date() > window(t['window'])[1], 'confirmation window has not ended; no peeking')
                require(not t.get('compromised'), 'confirmation was exposed outside its fixed evaluation')
                require(t.get('sealed_data_refs'), 'seal confirmation data after its window closes')
            budget_require(m['budget']['attempts'] is None or s['used']['attempts'] < m['budget']['attempts'], 'attempts')
            for k, amount in t['resources'].items():
                require(k in ['seconds', 'data_calls', 'storage_bytes'], 'unknown resource')
                budget_require(m['budget'][k] is None or s['used'][k]+amount <= m['budget'][k], k)
            token = uuid.uuid4().hex
            for k, amount in t['resources'].items(): s['used'][k] += amount
            s['used']['attempts'] += 1
            lease = {'trial_id': trial_id, 'owner': owner, 'token': token,
                     'expires_at': (now+timedelta(seconds=lease_seconds)).isoformat()}
            t['status'] = 'running'; t['attempts'].append({'token': token, 'status': 'running', 'at': now.isoformat()})
            s['lease'] = lease
            return lease
        return self._change('claim', {'trial_id': trial_id, 'owner': owner}, change)['result']

    @staticmethod
    def _owned(s, token):
        lease = s['lease']
        require(lease is not None and lease['token'] == token and datetime.fromisoformat(lease['expires_at']) > utcnow(), 'stale or expired lease')
        return s['trials'][lease['trial_id']]

    def heartbeat(self, token, *, lease_seconds=120):
        require(number(lease_seconds, minimum=1) and lease_seconds <= 3600, 'invalid lease duration')
        def change(s):
            self._owned(s, token)
            s['lease']['expires_at'] = (utcnow()+timedelta(seconds=lease_seconds)).isoformat()
        return self._change('heartbeat', {'token': token}, change)

    def recover(self, payload):
        required(payload, ['reason'])
        def change(s):
            lease = s['lease']
            require(lease is not None and datetime.fromisoformat(lease['expires_at']) <= utcnow(), 'only an expired lease can be recovered')
            t = s['trials'][lease['trial_id']]
            t['status'] = 'retryable'; t['attempts'][-1]['status'] = 'lease_expired'; s['lease'] = None
        return self._change('recover', payload, change)

    def finish(self, token, *, outcome, usage, reflection):
        outcome, usage, reflection = map(persistent_value, (outcome, usage, reflection))
        required(reflection, ['observed', 'explanation', 'next_action', 'memory_application'])
        def change(s):
            t = self._owned(s, token)
            require(t['kind'] == 'diagnostic', 'research outcomes must be computed by the fixed evaluator')
            validate_reflection(t, self.mandate(s), reflection)
            required(outcome, ['evidence_refs', 'finding'])
            require(outcome['evidence_refs'], 'diagnosis needs evidence')
            for ref in outcome['evidence_refs']: verify_ref(ref, self.workspace)
            if STAGES.get(t.get('stage')) == 'engineering':
                provider_hashes = {canonical_hash(p) for p in self.mandate(s)['benchmarks'].values()}
                def check_accounts(value):
                    if isinstance(value, dict):
                        if 'account_id' in value and 'identity' in value:
                            require(canonical_hash(value['identity']) == value['account_id'] and
                                    value['identity'].get('computation_files', {}).get('provider') in provider_hashes,
                                    'engineering account differs from frozen Base provider')
                        for child in value.values(): check_accounts(child)
                    elif isinstance(value, list):
                        for child in value: check_accounts(child)
                check_accounts(outcome['finding'])
            self._settle(s, t, usage)
            t.update(status='completed', outcome={**outcome, 'status': 'diagnostic'}, reflection=reflection)
            t['evidence_status'] = evidence_status(outcome, diagnostic=True)
            t['archive_status'] = 'verified_refs'
            t['attempts'][-1]['status'] = 'completed'; s['lease'] = None
        return self._change('diagnostic_finish', {'token': token}, change)

    @staticmethod
    def _settle(s, t, usage):
        for k, reserved in t['resources'].items():
            require(number(usage.get(k)), 'usage receipt missing', resource=k)
            previous = t['attempts'][-1].get('settled_usage', {}).get(k, reserved)
            s['used'][k] += usage[k]-previous
        t['attempts'][-1]['settled_usage'] = deepcopy(usage)
        over = [k for k, limit in ResearchLedger.mandate(s)['budget'].items() if limit is not None and s['used'][k] > limit]
        if over:
            s['mode'] = 'paused'; s['next_reason'] = 'resource budget exceeded: '+', '.join(over)

    def fail(self, token, *, kind, reason):
        require(kind in ['transient', 'data', 'accounting', 'implementation', 'budget'], 'unknown failure class')
        def change(s):
            t = self._owned(s, token)
            t['status'] = 'retryable' if kind == 'transient' else 'blocked'
            t['attempts'][-1].update(status='failed', failure_class=kind, reason=reason)
            t['outcome'] = {'status': 'infrastructure_failure', 'kind': kind, 'reason': reason}
            t['evidence_status'] = 'blocked'
            t['reflection'] = {'pending': True, 'failure_reason': reason}
            s['lease'] = None
            if kind != 'transient': s['mode'] = 'paused'; s['next_reason'] = reason
            s['notifications'].append({'mode': s['mode'], 'reason': reason, 'at': utcnow().isoformat()})
        return self._change('failure', {'token': token, 'kind': kind, 'reason': reason}, change)

    def abandon(self, payload):
        required(payload, ['trial_id', 'reason', 'next_action'])
        def change(s):
            t = s['trials'][payload['trial_id']]
            require(t['status'] in ['planned', 'retryable', 'blocked'], 'cannot abandon live or completed trial')
            t['status'] = 'abandoned'; t['reflection'] = {
                **payload, 'observed': payload['reason'], 'explanation': payload['reason'],
                'memory_application': t['memory_application'], 'pending': False}
        return self._change('abandon', payload, change)

    def reflect(self, payload):
        payload = persistent_value(payload)
        required(payload, ['trial_id', 'observed', 'explanation', 'next_action', 'memory_application', 'failure_boundary'])
        def change(s):
            t = s['trials'][payload['trial_id']]
            require(t['status'] in ['completed', 'blocked', 'abandoned'], 'reflection needs a resolved trial')
            if payload.get('related_trial'):
                related = s['trials'][payload['related_trial']]
                require(related.get('repair_of') == t['trial_id'] and related['status'] == 'completed', 'reflection repair relation is invalid')
                require(bool(payload.get('learning_refs')), 'related reflection needs evidence refs')
            for ref in payload.get('learning_refs', []): verify_ref(ref, self.workspace)
            validate_reflection(t, self.mandate(s), {**payload, 'pending': False})
            t.setdefault('reflections', []).append(deepcopy(payload))
            t['reflection'] = {**deepcopy(payload), 'pending':False}
            if s['mode'] not in ['paused', 'waiting_data', 'waiting_observation']:
                s['next_reason'] = payload['explanation']; s['next_action'] = payload['next_action']
        return self._change('reflect', payload, change)

    def annotate_work(self, payload):
        """Append a sourced classification without changing historical plans or charges."""
        required(payload, ['reason', 'evidence_refs', 'trials'])
        require(bool(payload['evidence_refs']), 'work annotation needs evidence')
        for ref in payload['evidence_refs']: verify_ref(ref, self.workspace)
        def change(s):
            require(s['lease'] is None, 'annotate history outside an active execution')
            annotations = s.setdefault('work_annotations', {})
            for row in payload['trials']:
                required(row, ['trial_id', 'plan_hash', 'stage', 'parent_mechanism'])
                t = s['trials'][row['trial_id']]
                require(t['status'] in ['completed', 'blocked', 'abandoned'] and not t.get('stage'), 'annotation only classifies resolved legacy plans')
                require(t['plan_hash'] == row['plan_hash'] and row['stage'] in STAGES, 'work annotation identity or stage differs')
                require(t['kind'] != 'diagnostic' or row['stage'] not in ['candidate_evaluation', 'confirmation'], 'diagnostic history cannot become a full evaluation')
                require(row['trial_id'] not in annotations, 'historical work already classified')
                annotations[row['trial_id']] = {**deepcopy(row), 'reason': payload['reason'], 'evidence_refs': payload['evidence_refs']}
        return self._change('annotate_work', payload, change)

    def seal_data(self, payload):
        required(payload, ['trial_id', 'data_refs'])
        require(payload['data_refs'], 'empty confirmation data')
        for ref in payload['data_refs']: verify_ref(ref, self.workspace)
        def change(s):
            t = s['trials'][payload['trial_id']]
            require(t['kind'] == 'confirmation' and t['status'] == 'planned' and not t.get('sealed_data_refs'), 'confirmation data may be sealed exactly once before execution')
            require(utcnow().date() > window(t['window'])[1], 'confirmation window has not ended')
            require(not t.get('compromised'), 'confirmation sample was exposed')
            verify_ref(t['data_contract_ref'], self.workspace)
            t['sealed_data_refs'] = deepcopy(payload['data_refs']); t['data_sealed_at'] = utcnow().isoformat()
            s['mode'] = 'confirming'; s['next_reason'] = 'confirmation data sealed; run the fixed evaluation once'
        return self._change('seal_data', payload, change)

    def expose(self, payload):
        required(payload, ['window', 'reason', 'evidence_refs'])
        window(payload['window'])
        for ref in payload['evidence_refs']: verify_ref(ref, self.workspace)
        def change(s):
            s['exposures'].append({**payload['window'], 'reason':payload['reason'], 'external':True})
            for t in s['trials'].values():
                if t['kind'] == 'confirmation' and overlaps(t['window'], payload['window']):
                    t['compromised'] = payload['reason']
                    s['mode'] = 'paused'; s['next_reason'] = 'confirmation sample exposure reported'
        return self._change('exposure', payload, change)

    def import_history(self, payload):
        required(payload, ['last_round', 'reason', 'evidence_refs', 'attempts'])
        require(type(payload['last_round']) is int and payload['evidence_refs'], 'history requires a round and evidence')
        for ref in payload['evidence_refs']: verify_ref(ref, self.workspace)
        def change(s):
            require(s['lease'] is None, 'import history outside an active execution')
            require(payload['last_round'] >= s['last_round'], 'history cannot move round numbering backwards')
            for attempt in payload['attempts']:
                required(attempt, ['attempt_id','observed_at','formula_key','formula','window','outcome','usage'])
                require(attempt['attempt_id'] not in s['external_trials'], 'external attempt already recorded')
                window(attempt['window'])
                observed = datetime.fromisoformat(attempt['observed_at'])
                require(observed.tzinfo is not None and observed <= utcnow(), 'external observation time is invalid')
                require(set(attempt['usage']) == {'seconds','data_calls','storage_bytes'} and
                        all(number(v) for v in attempt['usage'].values()), 'external attempt needs usage')
                s['external_trials'][attempt['attempt_id']] = {**deepcopy(attempt), 'evidence_refs':payload['evidence_refs'],
                    'qualification':'reported outside protocol; never independently certified'}
                s['exposures'].append({**attempt['window'], 'reason':'external trial '+attempt['attempt_id']})
                if observed >= datetime.fromisoformat(s['versions'][0]['registered_at']):
                    s['used']['trials'] += 1
                    for resource,amount in attempt['usage'].items(): s['used'][resource] += amount
                for t in s['trials'].values():
                    if t['kind'] == 'confirmation' and overlaps(t['window'],attempt['window']):
                        t['compromised'] = 'external trial '+attempt['attempt_id']; s['mode'] = 'paused'
                        s['next_reason'] = 'confirmation sample exposed outside protocol'
            s['last_round'] = payload['last_round']
            if any(v is not None and s['used'][k] > v for k,v in self.mandate(s)['budget'].items()):
                s['mode'] = 'paused'; s['next_reason'] = 'reported external attempts exceed budget'
            s['history_import_reason'] = payload['reason']
        return self._change('import_history', payload, change)

    def handoff(self, *, compact=False):
        result = self.status(); s = result['state']; m = self.mandate(s)
        output = {'lane': s['lane'], 'mode': s['mode'], 'objective': m['objective'], 'target': m['target'],
            'mandate_sha256': s['versions'][s['active_version']]['sha256'], 'next_round': s['last_round']+1,
            'benchmarks': {role:{'strategy_id':p.get('strategy_id'), 'identity':canonical_hash(p)} for role,p in m['benchmarks'].items()},
            'next_reason': s['next_reason'], 'next_action': s.get('next_action'), 'resume_condition': s.get('resume_condition'),
            'budget_remaining': {k: None if v is None else max(0, v-s['used'][k]) for k, v in m['budget'].items()},
            'known_legacy_trials': len(s['legacy_decisions']), 'history_complete': s['history_complete'], 'external_trials':s['external_trials'],
            'history_note': s['history_note'], 'new_trials': len(s['trials']), 'confirmations_used': s['confirmations'],
            'directions': s['directions'], 'pending_trials': {k:t for k,t in s['trials'].items() if t['status'] in ['planned','retryable','running']},
            'last_outcomes': [{'trial_id':k, 'outcome':t.get('outcome'), 'reflection':t.get('reflection')} for k,t in list(s['trials'].items())[-5:]],
            'lease': s['lease'], 'ledger_sha256': result['sha256'], 'deployment_allowed': False,
            'live_nomination': {'rule': 'higher_net_return_and_no_deeper_drawdown', 'switch': 'owner_nomination',
                                'command': 'python -m ops.live_shortlist'}}
        output['work_counts'] = counts(s)
        output['plan_allocation'] = m.get('plan_allocation')
        output['confirmations_remaining'] = m['statistics']['max_confirmations'] - s['confirmations']
        if compact:
            for name in ['directions', 'last_outcomes', 'external_trials']: output.pop(name)
            output['pending_trials'] = {k: t['status'] for k,t in output['pending_trials'].items()}
            output['generated_at'] = utcnow().isoformat()
        return output
