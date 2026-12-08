"""Checks for the authenticated, lane-independent order submission client."""
from importlib.util import module_from_spec, spec_from_file_location
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import sys

import pytest


def client():
    path = Path(__file__).resolve().parents[1] / 'ops/backtest_service/submit_orders.py'
    spec = spec_from_file_location('submit_orders_client', path)
    module = module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_submission_uses_one_authenticated_request_for_owned_inputs_and_orders(tmp_path, monkeypatch, capsys):
    module = client()
    input_file = tmp_path / 'input.json'
    input_file.write_text('{"sessions":[]}', encoding='utf8')
    legacy_file = tmp_path / 'legacy.json'
    legacy = {'schema':'qr-legacy-formation-v1','source_sha256':'b'*64,'formation_delay':1,
              'targets':[{'formation_date':'2024-01-02','ts_code':'600000.SH','target_weight':0.0}]}
    legacy_file.write_text(json.dumps(legacy), encoding='utf8')
    order = {'trade_date':'2024-01-02','ts_code':'600000.SH','side':'buy','quantity':100,
             'price':{'rule':'market_open'}}
    spec_file = tmp_path / 'spec.json'
    spec_file.write_text(json.dumps({'trial_id':'trial','task_id':'task','lane':'any_lane','accounts':[
        {'role':'candidate','cohort':'continuous','scenario':'normal','input_file':str(input_file),
         'input_sha256':sha256(input_file.read_bytes()).hexdigest(),'orders':[order],
         'legacy_file':str(legacy_file),'legacy_sha256':sha256(legacy_file.read_bytes()).hexdigest()},
        {'role':'base','cohort':'continuous','scenario':'normal','input_file':str(input_file),'orders':[]}]}), encoding='utf8')
    calls = []
    reads = []
    original_read = Path.read_bytes
    def read_bytes(path):
        if path.resolve() == input_file.resolve():
            reads.append(path)
        return original_read(path)

    class Response(BytesIO):
        def __enter__(self): return self
        def __exit__(self, *args): self.close()

    class Opener:
        def open(self, request, timeout):
            data = json.loads(request.data)
            calls.append((request.full_url, data))
            if request.full_url.endswith('/order-plans'):
                return Response(json.dumps({'trial_id':'trial','definition_sha256':'a'*64}).encode())
            return Response(b'{"run_id":"one","state":"queued"}')

    def opener(*handlers):
        assert isinstance(handlers[0], module.ProxyHandler) and not handlers[0].proxies
        return Opener()

    monkeypatch.setattr(module, 'build_opener', opener)
    monkeypatch.setattr(Path, 'read_bytes', read_bytes)
    monkeypatch.setenv('QR_BACKTEST_TOKEN', 'a'*32)
    monkeypatch.setenv('QR_BACKTEST_URL', 'http://127.0.0.1:8765')
    monkeypatch.setattr(sys, 'argv', ['submit_orders', '--spec', str(spec_file)])
    module.main()
    module.main()
    capsys.readouterr()
    first, run, second, repeated = calls
    assert first[0].endswith('/order-plans') and run[0].endswith('/runs')
    assert first[1] == second[1] and run[1]['idempotency_key'] == repeated[1]['idempotency_key']
    assert len(first[1]['inputs']) == 1
    assert len(reads) == 2  # one read per submission, shared by both accounts
    assert first[1]['accounts'][0]['orders'] == [order]
    assert first[1]['accounts'][0]['legacy'] == legacy and 'legacy' not in first[1]['accounts'][1]
    assert first[1]['accounts'][0]['input_id'] == first[1]['accounts'][1]['input_id']
    assert 'orders_ref' not in first[1]['accounts'][0]


def test_frozen_input_change_is_rejected_before_upload(tmp_path, monkeypatch):
    module = client()
    input_file = tmp_path / 'input.json'
    input_file.write_text('{"sessions":[]}', encoding='utf8')
    spec_file = tmp_path / 'spec.json'
    spec_file.write_text(json.dumps({'trial_id':'trial','task_id':'task','lane':'any_lane','accounts':[
        {'role':'candidate','cohort':'continuous','scenario':'normal','input_file':str(input_file),
         'input_sha256':'0'*64,'orders':[]}]}), encoding='utf8')
    monkeypatch.setenv('QR_BACKTEST_TOKEN', 'a'*32)
    monkeypatch.setenv('QR_BACKTEST_URL', 'http://127.0.0.1:8765')
    monkeypatch.setattr(sys, 'argv', ['submit_orders', '--spec', str(spec_file)])
    class Opener:
        def open(self, *args, **kwargs): pytest.fail('must not upload changed input')
    monkeypatch.setattr(module, 'build_opener', lambda *args: Opener())
    with pytest.raises(ValueError, match='differs from the frozen input_sha256'):
        module.main()


def test_duplicate_order_fields_are_rejected_before_upload(tmp_path, monkeypatch):
    module = client()
    spec_file = tmp_path / 'spec.json'
    spec_file.write_text('{"trial_id":"t","task_id":"t","lane":"x","accounts":['
                         '{"quantity":100,"quantity":200}]}', encoding='utf8')
    monkeypatch.setenv('QR_BACKTEST_TOKEN', 'a'*32)
    monkeypatch.setenv('QR_BACKTEST_URL', 'http://127.0.0.1:8765')
    monkeypatch.setattr(sys, 'argv', ['submit_orders', '--spec', str(spec_file)])
    monkeypatch.setattr(module, 'build_opener', lambda *args: pytest.fail('must not upload'))
    with pytest.raises(ValueError, match='duplicate_json_field'):
        module.main()


@pytest.mark.parametrize('order_payload', [
    dict(input_file='unused', orders=[]), dict(orders_ref={'sha256': 'c'*64, 'bytes': 2})])
def test_long_admitted_preflight_uses_original_key_for_normal_and_combined_submit(tmp_path, monkeypatch, order_payload):
    from types import SimpleNamespace
    from quant_research_backtest_service import cli

    calls = []
    class SlowService:
        def open(self, request, timeout):
            body = json.loads(request.data)
            calls.append((request.full_url, body))
            # R85 continuous took 281 s to prepare and exceeded the old 60 s submission timeout.
            if timeout < 281:
                raise TimeoutError()
            return BytesIO(json.dumps(dict(trial_id='trial', definition_sha256='f'*64,
                                           run_id='a'*32)).encode())
    url = 'http://127.0.0.1:8765'
    monkeypatch.setenv('QR_BACKTEST_TOKEN', 'a'*32)
    monkeypatch.setenv('QR_BACKTEST_URL', url)
    monkeypatch.setattr(cli, 'build_opener', lambda *args: SlowService())
    args = SimpleNamespace(url=url, action='submit', trial_id='trial', definition_sha256='f'*64, idempotency_key='same')
    assert cli._client(args)['run_id'] == 'a'*32
    module = client()
    spec = tmp_path/'admitted.json'
    spec.write_text(json.dumps(dict(trial_id='trial', task_id='task', lane='trend_following',
        admission_sha256='e'*64, use_admitted_inputs=True, accounts=[dict(role='candidate',
        cohort='continuous', scenario='normal', input_sha256='b'*64, **order_payload)])))
    monkeypatch.setattr(module, 'build_opener', lambda *args: SlowService())
    monkeypatch.setattr(sys, 'argv', ['submit_orders', '--spec', str(spec), '--idempotency-key', 'same'])
    module.main()
    assert calls[0] == calls[-1] and calls[1][0].endswith('/order-plans')
    transmitted = calls[1][1]['accounts'][0]
    if 'orders_ref' in order_payload:
        assert transmitted['orders_ref'] == order_payload['orders_ref'] and 'orders' not in transmitted


@pytest.mark.parametrize("schema", ["qr-etf-orders-v1", "qr-etf-formed-orders-v1"])
def test_etf_opening_clock_is_bound_to_frozen_input(tmp_path, schema):
    module = client()
    path = tmp_path / "market.json"
    path.write_text(json.dumps({"schema": schema, "account": {}}))
    spec = dict(trial_id="etf", task_id="clock", lane="adaptive_etf_rotation",
                accounts=[dict(role="base", cohort="continuous", scenario="normal",
                               input_file=path.name, orders=[])])
    def frozen(**options):
        return module.plan_request({**spec, **options}, path)["inputs"]["input0"]["account"]
    assert frozen() == frozen(opening_clock="legacy_v1") == {}
    assert frozen(opening_clock="pre_open_v2") == {"opening_clock": "pre_open_v2"}
    with pytest.raises(ValueError, match="Unknown opening clock"):
        frozen(opening_clock="next")
    path.write_text(json.dumps({"schema": schema, "account": {"opening_clock": "legacy_v1"}}))
    with pytest.raises(ValueError, match="differs"):
        frozen(opening_clock="pre_open_v2")
