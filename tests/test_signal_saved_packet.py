"""Opt-in exact upgrade check against a retained, admitted signal provider."""
from copy import deepcopy
import json
import os
from pathlib import Path
import sys
import subprocess
from types import SimpleNamespace

import pandas as pd
import pytest

from quant_research.continuity.execution import provider_call
from quant_research_signal_runtime import adapter, provider
from quant_research_signals.model import SignalSpec


@pytest.mark.parametrize('changed', ['window', 'raw_quotes_ref', 'execution_panel_identity'])
def test_retained_market_rejects_changed_scope_or_data(tmp_path, monkeypatch, changed):
    path = os.environ.get('QR_SIGNAL_REFERENCE_PROVIDER')
    if not path:
        pytest.skip('use retained admitted market inputs explicitly')
    from quant_research.adapters.storage import RunStore
    from quant_research_signal_runtime.market import assemble_market

    monkeypatch.delenv('QR_STORAGE_BACKEND', raising=False)
    original = json.loads(Path(path).read_bytes())
    packet = json.loads(Path(original['config']['packet_ref']['path']).read_bytes())
    market_path = Path(packet['market_ref']['path'])
    config = json.loads((market_path.parent/'config.json').read_bytes())
    retained = json.loads(market_path.read_bytes())
    item = next(iter(retained['cohorts']['continuous']['locked_source_refs']))
    store = RunStore(tmp_path)
    if changed == 'window':
        retained['cohorts']['continuous']['window']['end'] = '2026-01-01'
    else:
        ref = retained['cohorts']['continuous']['locked_source_refs'][item]
        source = json.loads(Path(ref['path']).read_bytes())
        if changed == 'raw_quotes_ref':
            source['raw_quotes_ref']['sha256'] = '0'*64
        else:
            source['execution_panel_identity'] = 'different'
        store.freeze('changed-source.json', source)
        retained['cohorts']['continuous']['locked_source_refs'][item] = provider.reference(tmp_path/'changed-source.json')
    store.freeze('retained.json', retained)
    config['retained_market_ref'] = provider.reference(tmp_path/'retained.json')
    with pytest.raises(ValueError, match='retained source'):
        assemble_market(config, tmp_path/'output')


def assert_cli_receipt(result, root):
    assert result['status'] == 'passed'
    modules = result['dependency_receipt']['economic_modules']
    assert any(row.get('module') == 'quant_research_signal_runtime.release' for row in modules)
    assert result['installation']['source_root'] == str(root/'src/quant_research')


def test_retained_provider_and_current_signal_payloads_are_exact():
    path = os.environ.get('QR_SIGNAL_REFERENCE_PROVIDER')
    if not path:
        pytest.skip('set QR_SIGNAL_REFERENCE_PROVIDER to the admitted frozen reference')
    original = json.loads(Path(path).read_bytes())
    reference_provider = {**deepcopy(original), 'function': 'load'}
    packet, _, _, golds, _ = provider_call(
        reference_provider, {'lane': provider.LANE, 'execution': {'initial_cash': 100_000_000},
                             'require_dependency_modules': True}, Path.cwd())
    view = adapter.read_inputs(packet['references'], packet['formats'], packet['limitations'])
    binding = adapter.specification_identity(view, shared_preparation=True)
    specifications = []
    for frozen in packet['specifications']:
        body = {**frozen, **binding}
        for field in ('mechanism', 'preparation'):
            if body[field] is None:
                continue
            module, name = body[field].rsplit('.', 1)
            if module == 'quant_research_signals.adapter':
                module = 'quant_research_signal_runtime.adapter'
            body[field] = getattr(sys.modules[module], name)
        body['roles'], body['limitations'] = tuple(body['roles']), tuple(body['limitations'])
        specifications.append(SignalSpec(**body))
    actual = adapter.build_signals(specifications, view)
    roles = 0
    for expected, observed in zip(golds, actual):
        assert set(expected.targets) == set(observed.targets)
        for role in expected.targets:
            old_target, old_details = adapter.legacy_output(expected, role)
            new_target, new_details = adapter.legacy_output(observed, role)
            pd.testing.assert_frame_equal(old_target, new_target, check_exact=True)
            assert set(old_details) == set(new_details)
            for name, value in old_details.items():
                if isinstance(value, pd.DataFrame):
                    pd.testing.assert_frame_equal(value, new_details[name], check_exact=True)
                elif isinstance(value, pd.Index):
                    pd.testing.assert_index_equal(value, new_details[name], exact=True)
                else:
                    assert value == new_details[name]
            roles += 1
    print({'definitions': len(actual), 'role_payloads_exact': roles, 'account_replays': 0})


def test_committed_batch_freeze_and_cli_entry(tmp_path, monkeypatch):
    if os.environ.get('QR_SIGNAL_COMMITTED_ENTRY') != '1':
        pytest.skip('run explicitly after committing the executable closure')
    from quant_research_signal_runtime import workflow
    from quant_research.adapters.storage import RunStore

    descriptor_path = Path(os.environ['QR_SIGNAL_REFERENCE_PROVIDER'])
    original = json.loads(descriptor_path.read_bytes())
    packet = json.loads(Path(original['config']['packet_ref']['path']).read_bytes())
    period_path = descriptor_path.parent/'period-plan.json'
    period = json.loads(period_path.read_bytes())
    root = Path(__file__).resolve().parents[1]
    adapter.source_identity(shared_preparation=True)
    declarations = []
    for frozen in packet['specifications']:
        body = {key: value for key, value in frozen.items() if key not in ('code_files', 'input_hashes', 'environment')}
        for field in ('mechanism', 'preparation'):
            if body[field]:
                body[field] = body[field].replace('quant_research_signals.adapter.', 'quant_research_signal_runtime.adapter.')
        declarations.append(body)
    base = original['config']['item_id']
    items = [row['definition']['item_id'] for row in declarations if row['definition']['item_id'] != base]
    config = {key: packet[key] for key in ('references', 'formats', 'limitations', 'source_refs', 'scope', 'market_ref')}
    config.update(snapshot_root=str(Path(packet['snapshot_manifest']['path']).parent), specifications=declarations,
                  item_ids=items, base_config={key: value for key, value in original['config'].items() if key != 'packet_ref'},
                  base_metadata={key: original[key] for key in ('strategy_id', 'reference_refs')},
                  feasibility_refs={item: provider.reference(next((descriptor_path.parent/'campaigns'/item).glob('*/feasibility.json')))
                                    for item in items},
                  output_root=str(tmp_path/'campaigns'), account_cache=str(tmp_path/'accounts'))
    RunStore(tmp_path).freeze('input.json', config)
    fixture = {'status': 'active', 'run_id': 'committed-entry-fixture', 'lane': provider.LANE,
               'period_plan_ref': provider.reference(period_path), 'started_at': period['as_of']}
    monkeypatch.setattr(workflow, 'task', lambda *args: fixture)
    frozen = workflow.freeze_batch(SimpleNamespace(workspace=root), run_id=fixture['run_id'],
                                  input_ref=provider.reference(tmp_path/'input.json'), destination=tmp_path/'batch')
    request = json.loads(Path(os.environ['QR_SIGNAL_REFERENCE_REQUEST']).read_bytes())
    new_provider = json.loads(Path(frozen['provider_ref']['path']).read_bytes())
    request['mandate']['purpose'] = 'research'
    request['mandate']['benchmarks'][request['mandate']['target']] = new_provider
    request['experiment'] = next(row['definition'] for row in declarations if row['definition']['item_id'] == base)
    RunStore(tmp_path).freeze('request.json', request)
    output = tmp_path/'cli-entry.json'
    environment = {key: value for key, value in os.environ.items() if key != 'QR_STORAGE_BACKEND'}
    environment['PYTHONPATH'] = str(root/'src')
    process = subprocess.run([sys.executable, '-B', '-m', 'quant_research_signal_runtime',
                              '--provider', frozen['provider_ref']['path'], '--request', str(tmp_path/'request.json'),
                              '--workspace', str(root), '--output', str(output)],
                             cwd=root, env=environment,
                             capture_output=True, text=True, encoding='utf-8', timeout=180,
                             creationflags=subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0)
    (tmp_path/'cli-entry.log').write_text(process.stdout+process.stderr, encoding='utf-8')
    assert process.returncode == 0, process.stdout+process.stderr
    result = json.loads(output.read_bytes())
    assert_cli_receipt(result, root)
    print({'committed_cli_seconds': result['seconds'], 'provider_ref': frozen['provider_ref'],
           'formal_state_mutations': 0, 'account_replays': 0})
