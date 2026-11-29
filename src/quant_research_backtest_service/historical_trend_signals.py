"""Regenerate archived trend formations from the exact numbered input recipe."""
import ast
from pathlib import Path
import socket
from types import ModuleType
from unittest.mock import patch

import pandas as pd

from quant_research.adapters import central
from quant_research.continuity.contracts import require
from quant_research.core.experiment import canonical_hash

from .historical_trend_legacy import _deny_network, _module, _stage


def _replace_refs(value, files):
    if isinstance(value, dict):
        if {'path', 'sha256'} <= set(value):
            return files.get(value['sha256'], value)
        return {key: _replace_refs(item, files) for key, item in value.items()}
    if isinstance(value, list):
        return [_replace_refs(item, files) for item in value]
    return value


def _refs(value):
    if isinstance(value, dict):
        if {'path', 'sha256'} <= set(value):
            yield value
        else:
            for key, item in value.items():
                if key != 'base_accounts':
                    yield from _refs(item)
    elif isinstance(value, list):
        for item in value:
            yield from _refs(item)


def _period_signal_module(source, window):
    tree = ast.parse(source.read_bytes(), filename=str(source))
    signal, = [node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == 'targets']
    changes = []

    class Boundaries(ast.NodeTransformer):
        def visit_Constant(self, node):
            bounds = {'2021-07-01': window['start'], '2026-07-16': window['end']}
            if node.value not in bounds:
                return node
            changes.append(node.value)
            return ast.copy_location(ast.Constant(bounds[node.value]), node)

    Boundaries().visit(signal)
    require(changes == ['2021-07-01', '2026-07-16'], 'legacy imported trend target boundaries changed')
    module = ModuleType('quant_research.lanes._period_original_etf')
    module.__package__ = 'quant_research.lanes'
    module.__file__ = str(source)
    exec(compile(ast.fix_missing_locations(tree), str(source), 'exec'), module.__dict__)
    return module


class _Snapshot:
    """The historical feature producer reads just the named byte-pinned source tables."""
    def __init__(self, campaign, ref):
        self.campaign = campaign
        self.ref = ref
        self.entries = campaign.document(ref)['entries']
        self.root = campaign.input_root / 'imported-signal' / ref['sha256']
        entry = self.entries['actions_share_actions']
        require(entry['file'] == 'actions_share_actions.json', 'unexpected old trend action path')
        reference = self.reference('actions_share_actions')
        _stage(campaign.resolve(reference), self.root / entry['file'], entry['sha256'])

    def reference(self, name):
        entry = self.entries[name]
        require(Path(entry['file']).name == entry['file'], 'historical target snapshot leaves its root')
        return {'path': str(Path(self.ref['path']).parent / entry['file']), 'sha256': entry['sha256']}

    def table(self, name):
        return pd.read_parquet(self.campaign.resolve(self.reference(name)))


class TrendPeriodSignals:
    def __init__(self, campaign, engine):
        self.campaign = campaign
        self.native = engine == 'PeriodTrend'
        self.modules = {}
        self.prepared = {}
        self.features = {}
        self.sources = {}

    def prepare(self, role):
        if role in self.prepared:
            self.campaign.account.historical_replay_sources = self.sources[role]
            return self.prepared[role]
        owner = self.campaign
        actual_role = owner.plan['research_policy']['role_mapping'][role]
        pid = owner.row['providers'][actual_role]
        if owner.route is not None:
            targets, decisions, receipt, provenance = owner.route.signal(actual_role)
        elif self.native:
            require(owner.period['providers'][pid]['status'] == 'prepared',
                    'legacy trend target inputs were not admitted', role=role)
            targets, decisions, receipt, provenance = self._standard(actual_role, pid)
        else:
            source = owner.period['providers'][pid]
            require(source['status'] == 'prepared', 'legacy trend target inputs were not admitted', role=role)
            targets, decisions, receipt, provenance = self._imported(actual_role, source)
        targets = targets.rename_axis('formation_date')
        direction = owner.plan['target_directions'][role]
        expected, metadata = owner.account.targets(owner.request['experiment']['item_id'], direction)
        pd.testing.assert_frame_equal(targets, expected, check_exact=True)
        pd.testing.assert_frame_equal(receipt, metadata['receipt'], check_exact=True)
        require(pd.DatetimeIndex(decisions).equals(metadata['decisions']), 'archived trend formation dates changed', role=role)
        # Providers used the same declared-target adapter. Preserve the exact
        # original planning metadata while supplying newly calculated inputs.
        details = {**metadata, 'decisions': pd.DatetimeIndex(decisions), 'receipt': receipt}
        owner.account.historical_replay_sources = self.sources[role] = provenance
        self.prepared[role] = targets, details
        return targets, details

    def _standard(self, role, pid):
        targets, details, provenance = self.source_preparation(role, pid)
        return targets, details['decisions'], details['receipt'], provenance

    def source_preparation(self, role, pid):
        """Evaluate the original standard recipe without opening its saved outputs."""
        owner = self.campaign
        original = owner.original
        item = original['items'][owner.row['candidate_id']]
        definition, = [row for row in item['definitions'] if row['trial_id'] == owner.row['trial_id']]
        require(definition['experiment'] == owner.row['experiment'], 'original trend definition differs from the catalogue')
        provider = definition['candidate'] if role == 'candidate' else definition['controls'][role]
        require(canonical_hash(provider) == pid, 'archived trend role provider binding changed', role=role)
        aliases = {sha: row['local_ref'] for sha, row in original['files'].items()}
        target_manifest = owner.document(owner.period['target_manifest_ref'])
        protocol = owner.document(target_manifest['protocol_ref'])
        require(protocol['window'] == owner.request['window']
                and protocol['input_catalog_ref'] == owner.catalog['native_inputs_ref'],
                'archived trend formation preparation protocol differs')
        config = _replace_refs(provider['config'], aliases)
        config['admission_ref'] = protocol['admission_ref']
        gate = owner.document(config['admission_ref'])
        config['account_code_ref'], = [
            ref for ref in gate['account_code_refs'] if ref['sha256'] == config['account_code_ref']['sha256']
        ]
        require(canonical_hash(config) == target_manifest['providers'][pid]['config_identity'],
                'archived trend role configuration differs from original formation', role=role)
        engine_inputs = owner.document(gate['runtime_ref'])
        # Resolve and hash the approved input graph outside the offline policy scope.
        for ref in [*_refs(config), gate['runtime_ref'], *engine_inputs['sources'].values(),
                    *(_replace_refs(r, aliases) for r in provider['dependencies'])]:
            owner.resolve(ref)
        entry = _replace_refs(provider['entrypoint'], aliases)
        path = owner.resolve(entry)
        request = {**owner.request, 'workspace': str(owner.workspace), 'config': config,
                   'constraints': {'assets': gate['ready_symbols']}}

        def pinned(ref, workspace):
            require(ref['sha256'] in owner.paths, 'legacy trend policy requested an unpinned source', path=ref['path'])
            return owner.paths[ref['sha256']]

        with (patch.object(central, 'resolve_evidence', pinned),
              patch.object(socket.socket, 'connect', _deny_network),
              patch.object(socket.socket, 'connect_ex', _deny_network),
              patch.object(socket, 'create_connection', _deny_network)):
            if entry['sha256'] not in self.modules:
                self.modules[entry['sha256']] = _module('_archived_trend_signal_' + entry['sha256'], path)
            prepared = getattr(self.modules[entry['sha256']], provider['function'])(request)
        receipt = prepared['details']['receipt'].copy()
        receipt['source_qualified'] = 1
        return prepared['targets'], {**prepared['details'], 'receipt': receipt}, {
            'original_signal_provider': pid, 'original_signal_entrypoint': entry['sha256'],
            'original_signal_config': canonical_hash(config), 'original_signal_runtime': gate['runtime_ref']['sha256'],
        }

    def _imported(self, role, source):
        owner = self.campaign
        generation = Path(source['target_ref']['path']).parents[3].name
        require(generation in ('imported-etf-period-targets-v2', 'imported-etf-period-targets-v4',
                               'imported-etf-period-targets-v5'), 'unsupported imported trend source vintage')
        archive = owner.original
        latest_protocol = owner.document(archive['protocol_ref'])
        tie_ref = latest_protocol['old_tie_projection_ref']
        snapshots = {}
        while True:
            snapshot_ref = archive['snapshot_ref']
            snapshots[Path(snapshot_ref['path']).parents[1].name] = snapshot_ref
            if 'prior_manifest_ref' not in archive:
                break
            archive = owner.document(archive['prior_manifest_ref'])
        require(generation in snapshots, 'imported trend source snapshot does not identify the role vintage')
        if generation not in self.features:
            input_snapshot = _Snapshot(owner, snapshots[generation])
            signal_path = owner.resolve(archive['source_ref'])
            function = _period_signal_module(signal_path, owner.request['window'])
            if generation != 'imported-etf-period-targets-v2':
                old = _Snapshot(owner, snapshots['imported-etf-period-targets-v2'])
                path = owner.resolve(tie_ref)
                tree = ast.parse(path.read_bytes(), filename=str(path))
                alignment, = [node for node in ast.walk(tree) if isinstance(node, ast.FunctionDef) and node.name == 'align']
                names = {'pd': pd, 'oldshares': old.table('shares'), 'tie_audit': [],
                         'original_align': function.align_available}
                exec(compile(ast.Module(body=[alignment], type_ignores=[]), str(path), 'exec'), names)
                function.align_available = names['align']
            inputs = function.build(input_snapshot)
            sources = {'original_signal_entrypoint': archive['source_ref']['sha256'],
                       'original_signal_snapshot': snapshots[generation]['sha256']}
            if generation != 'imported-etf-period-targets-v2':
                sources.update(original_signal_tie_projection=tie_ref['sha256'],
                               original_signal_tie_reference=snapshots['imported-etf-period-targets-v2']['sha256'])
            self.features[generation] = function.targets, inputs, sources
        run, inputs, sources = self.features[generation]
        directions = {'candidate': 1, 'control': 0, 'reverse': -1}
        formula = owner.row['experiment']['formula_key'].split(':')[1]
        return (*run(inputs, 'trend_following', formula, direction=directions[role]), sources)
