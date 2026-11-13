"""Frozen six-day production bridge for the native trend decision path.

The archive is a read-only oracle.  This test never imports or executes its
legacy engine; it verifies the indexed source and compares the entire core
result, including component state signals and execution policy.
"""
from __future__ import annotations

import hashlib
import io
import json
import time
import zipfile
from pathlib import Path

import pandas as pd

from quant_research.continuity.contracts import verify_ref
from quant_research_signal_runtime.trend_deployed import decision, market_frames, prepare_market
from quant_research_signals.trend_components import scan_component
from quant_research.markets import trend_account
from quant_research_signal_runtime.observation import observe_process


INDEX = Path(r"\\FNOS\backtesting_archive\quant_research\tests\three-lane-input-readiness-20261113\trend\input-index-v4.json")
INDEX_SHA = "09bdddb573a24e8b5554950f15cc4173191d758b35ed7563c3787be6e078b95d"
CONFIG_SHA = "07c06ef5dba6c001510442aa43247c12469347358ada22ddb0ec6f01a21daeaf"


def test_six_frozen_daily_core_results_exact():
    assert hashlib.sha256(INDEX.read_bytes()).hexdigest() == INDEX_SHA
    index = json.loads(INDEX.read_bytes())
    archive = verify_ref(index["production_oracle"]["frozen_inputs_archive"], Path.cwd())
    with zipfile.ZipFile(archive) as frozen:
        member = "inputs/effective_config.original.json"
        assert hashlib.sha256(frozen.read(member)).hexdigest() == CONFIG_SHA
        quote_member = next(name for name in frozen.namelist()
                            if name.startswith("inputs/quotes/") and name.endswith(".parquet"))
        quotes = pd.read_parquet(io.BytesIO(frozen.read(quote_member)))
        examples = sorted(name for name in frozen.namelist()
                          if name.startswith("production_bridge/") and name.endswith("result.original.json"))
        assert len(examples) == 6
        for example in examples:
            folder = example.rsplit("/", 1)[0]
            oracle = json.loads(frozen.read(example))
            day = oracle["as_of_date"]
            portfolio = json.loads(frozen.read(f"{folder}/portfolio.input.json"))
            config = json.loads(frozen.read(f"{folder}/effective_config.original.json"))
            assert config["production"]["manifest"]["family_mix_config"] == json.loads(
                frozen.read(member))["production"]["manifest"]["family_mix_config"]
            symbols = pd.read_csv(io.BytesIO(frozen.read(f"{folder}/compatible_pool.csv"))).ts_code.tolist()
            actual = decision(day, portfolio, quotes=quotes, symbols=symbols, config=config)
            assert json.dumps(actual, sort_keys=True, allow_nan=False) == json.dumps(
                oracle["result"], sort_keys=True, allow_nan=False), day


def test_source85_observed_signal_bars_and_csv_float_parsing(monkeypatch):
    """A valuation halt is account-visible but absent from the signal CSV."""
    monkeypatch.delenv("QR_STORAGE_BACKEND",raising=False)
    index=json.loads(INDEX.read_bytes())
    catalog=json.loads(verify_ref(index["old_source85_catalog"],Path.cwd()).read_bytes())
    admission=json.loads(verify_ref(catalog["cohorts"]["cash_start_2025"]["admission_ref"],Path.cwd()).read_bytes())
    runtime=json.loads(verify_ref(admission["runtime_ref"],Path.cwd()).read_bytes())
    quotes=pd.read_parquet(verify_ref(runtime["sources"]["quotes"],Path.cwd()))
    symbols=["159901.SZ","159845.SZ"]
    prepared=prepare_market(quotes,symbols)
    frame=prepared.frames["159901.SZ"]
    assert pd.Timestamp("2021-03-10") not in frame.index
    assert pd.Timestamp("2021-03-11") in frame.index
    csv_ref={"path":str(Path(runtime["root"])/"new-market"/"etf"/"159901.SZ.csv"),
             "sha256":runtime["new_market_identity"]["159901.SZ.csv"]}
    archived=pd.read_csv(verify_ref(csv_ref,Path.cwd()))
    archived.trade_date=pd.to_datetime(archived.trade_date,format="%Y%m%d")
    archived=archived.set_index("trade_date")
    assert frame.index.equals(archived.index)
    for actual,source in (("open","adj_open"),("high","adj_high"),("low","adj_low"),
                          ("close","adj_close"),("volume","volume"),("amount","amount"),
                          ("raw_close","close"),("adj_factor","adj_factor")):
        assert frame[actual].equals(archived[source]), (actual,source)
    config_ref={"path":runtime["configuration"],"sha256":runtime["configuration_sha256"]}
    config=json.loads(verify_ref(config_ref,Path.cwd()).read_bytes())
    aroon=next(x for x in config["production"]["manifest"]["family_mix_config"]["components"]
               if x["strategy"]=="aroon_hybrid")
    assert [scan_component("aroon_hybrid",market_frames(prepared,symbols,day)["159901.SZ"],day,aroon)
            for day in ("2021-04-13","2021-04-14")] == [0,1]
    source_row=quotes[(quotes.ts_code=="159845.SZ") &
                      (quotes.trade_date==pd.Timestamp("2024-07-24"))].iloc[0]
    direct=float(source_row.observed_close*source_row.observed_adj_factor)
    parsed=float(prepared.frames["159845.SZ"].loc["2024-07-24","close"])
    assert direct == 0.49545540000000005
    assert parsed == 0.4954554


def audit_saved_scans(output: Path):
    """Audit every frozen source scan; write the actual count and failures to NAS."""
    assert hashlib.sha256(INDEX.read_bytes()).hexdigest() == INDEX_SHA
    index = json.loads(INDEX.read_bytes())
    archive = verify_ref(index["production_oracle"]["frozen_inputs_archive"], Path.cwd())
    started = time.perf_counter()
    with zipfile.ZipFile(archive) as frozen:
        config = json.loads(frozen.read("inputs/effective_config.original.json"))
        components = config["production"]["manifest"]["family_mix_config"]["components"]
        scan_member = next(name for name in frozen.namelist()
                           if name.startswith("inputs/signal_scans/") and name.endswith(".parquet"))
        scan_identity = json.loads(frozen.read("inputs/signal_scan_identity.json"))
        market_sha = scan_identity["inputs"]["repaired_market_input.zip"]
        # The saved scans' own input identity is this repaired market archive.
        # The production bridge's quotes parquet has one additional valuation
        # row on 159901.SZ 2021-03-10 and is a different frozen input.
        market_archive = verify_ref({"path":"repaired_market_input.zip","sha256":market_sha},Path.cwd())
        with zipfile.ZipFile(market_archive) as market_zip:
            quotes = pd.concat((pd.read_csv(io.BytesIO(market_zip.read(name)))
                                for name in market_zip.namelist() if name.endswith(".csv")),ignore_index=True)
        scans = pd.read_parquet(io.BytesIO(frozen.read(scan_member)))
        symbols = pd.read_csv(io.BytesIO(frozen.read("inputs/compatible_pool.csv"))).ts_code.tolist()
        prepared=prepare_market(quotes,symbols)
        differences=[]
        count=0
        for row in scans.itertuples():
            day=row.formation_date
            expected_by_key=json.loads(row.scans_json)
            expected={}
            for key,values in expected_by_key.items():
                descriptor=json.loads(key)
                strategy=descriptor[2].get("strategy_name") if isinstance(descriptor[2],dict) else None
                if descriptor[1]=="MACDSignalGenerator":strategy="macd_cross"
                expected[strategy]=values
            frames=market_frames(prepared,symbols,day)
            for component in components:
                strategy=component["strategy"]
                for symbol,wanted in expected[strategy].items():
                    actual=scan_component(strategy,frames[symbol],day,component) if symbol in frames else "missing"
                    count+=1
                    if actual!=wanted:
                        differences.append(dict(day=day,strategy=strategy,symbol=symbol,actual=actual,expected=wanted))
        result=dict(schema="trend_native_saved_scan_audit_v1",index_sha256=INDEX_SHA,
                    frozen_inputs_sha256=index["production_oracle"]["frozen_inputs_archive"]["sha256"],
                    repaired_market_sha256=market_sha,scan_member=scan_member,
                    dates=len(scans),signals=count,differences=len(differences),
                    first_differences=differences[:20],elapsed_seconds=time.perf_counter()-started)
    output.parent.mkdir(parents=True,exist_ok=True)
    output.write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding="utf-8")
    return result


def audit_account(cohort: str, variant: str, output: Path):
    """Rerun one independent cash account and compare all eight archived tables."""
    if variant not in {"normal","cost","delay"}:
        raise ValueError("unknown trend account variant")
    paths=[Path("src/quant_research_signals")/name for name in ("trend_deployed.py","trend_components.py","trend_orders.py")]
    paths.append(Path("src/quant_research_signal_runtime/trend_deployed.py"))
    code_files={str(path).replace("\\","/"):hashlib.sha256(path.read_bytes()).hexdigest() for path in paths}
    index=json.loads(INDEX.read_bytes())
    catalog=json.loads(verify_ref(index["old_source85_catalog"],Path.cwd()).read_bytes())
    cell=catalog["cohorts"][cohort]
    admission=json.loads(verify_ref(cell["admission_ref"],Path.cwd()).read_bytes())
    runtime=json.loads(verify_ref(admission["runtime_ref"],Path.cwd()).read_bytes())
    config_ref=dict(path=runtime["configuration"],sha256=runtime["configuration_sha256"])
    config=json.loads(verify_ref(config_ref,Path.cwd()).read_bytes())
    pool_ref=dict(path=runtime["pool"],sha256=runtime["pool_sha256"])
    symbols=pd.read_csv(verify_ref(pool_ref,Path.cwd())).ts_code.tolist()
    quotes=pd.read_parquet(verify_ref(runtime["sources"]["quotes"],Path.cwd()))
    events=json.loads(verify_ref(runtime["sources"]["events"],Path.cwd()).read_bytes())
    # A deployed Base owns its 20-symbol universe, not the 94-symbol candidate
    # market.  Pool-external events must not create empty ledger rows.
    quotes=quotes[quotes.ts_code.isin(symbols)].copy()
    events=[event for event in events if event['symbol'] in set(symbols)]
    gold={name:pd.read_parquet(verify_ref(ref,Path.cwd())) for name,ref in cell["base_accounts"][variant].items()}
    dates=gold["daily_account"].trade_date.astype(str).tolist()
    cost,delay={"normal":(1.,1),"cost":(2.,1),"delay":(1.,2)}[variant]
    with observe_process() as measured:
        prepared=prepare_market(quotes,symbols)
        def decide(day,portfolio):
            return decision(day,portfolio,quotes=prepared,symbols=symbols,config=config)
        tables,audit=trend_account.replay(quotes,events,dates,decide,cost=cost,delay=delay,initial_cash=100000.)
    elapsed=measured['wall_seconds']
    output.mkdir(parents=True,exist_ok=True)
    comparisons={}
    for name,frame in tables.items():
        path=output/f"{name}.parquet"
        frame.to_parquet(path,index=True)
        try:
            pd.testing.assert_frame_equal(frame,gold[name],check_exact=True)
            comparisons[name]="exact"
        except AssertionError as exc:
            comparisons[name]=str(exc)[:1500]
    source_stable=all(hashlib.sha256(path.read_bytes()).hexdigest()==code_files[str(path).replace('\\','/')]
                      for path in paths)
    result={"schema":"trend_native_account_audit_v1","cohort":cohort,"variant":variant,
            "status":"passed" if all(v=="exact" for v in comparisons.values()) and audit.get("status")=="passed" else "failed",
            "dates":len(dates),"elapsed_seconds":elapsed,"config_ref":config_ref,
            "pool_ref":pool_ref,"source_refs":runtime["sources"],"code_files":code_files,
            "comparisons":comparisons,"audit":audit,"resources":measured,'source_stable':source_stable}
    if not source_stable or measured['peak_process_tree_rss_bytes'] > 8*2**30 or measured['observation_errors']:
        result['status']='failed'
    (output/"validation.json").write_text(json.dumps(result,ensure_ascii=False,indent=2,default=str),encoding="utf-8")
    return result


def latest_base(output: Path, *, run=False, resume=False, refreeze=False):
    """Exercise the public declaration/prepare and existing durable account runner.

    This engineering command freezes all eight periods, runs the six changed
    Base accounts, and verifies zero-replay resume. It never registers research.
    """
    from quant_research.adapters.storage import RunStore, read_json, write_json, file_hash
    from quant_research.continuity.execution import prepare
    from quant_research.core.experiment import canonical_hash
    from quant_research.runner import account_identity, execute_account
    from quant_research_signal_runtime import trend_base, trend_provider
    from trend_pilot import archived_request, SCOPE, CLOCK
    root = output.parent
    ref = trend_provider.reference
    if not run:
        assert not output.exists()
        output.mkdir(parents=True)
        sources = read_json(root/'latest-market/preparation.json')
        proof_path = root/'cash_start_2025/final-source/validation.json'
        proof = read_json(proof_path)
        code = {name: file_hash(module.__file__) for name, module in trend_base.native_modules().items()}
        assert proof['status'] == 'passed' and proof['source_stable']
        assert {name: proof['code_files']['src/'+name.replace('.', '/')+'.py'] for name in code} == code
        config_ref = ref(verify_ref(proof['config_ref'], Path.cwd()))
        validation = {'status': 'passed', 'code_files': code, 'config_sha256': config_ref['sha256'],
                      'symbols': sources['symbols'], 'account_validation_ref': ref(proof_path),
                      'scan_validation_ref': ref(root/'saved-scans-date-fix.json')}
        write_json(output/'validation.json', validation)
        manifest = {'schema': 'trend_deployed_base_v1', 'strategy_id': 'trend_current_default_family_mix',
                    'config_ref': config_ref, 'code_files': code, 'validation_ref': ref(output/'validation.json'),
                    'symbols': sources['symbols'], 'cohorts': sources['cohorts']}
        write_json(output/'base.json', manifest)
        definition = archived_request('TREND61-CLOSE-VWAP')['experiment']
        cohorts = {}
        for name, row in sources['cohorts'].items():
            spec = {'definition': definition, 'mechanism': 'quant_research_signals.trend.close_vwap',
                    'parameters': {'arm': 'trend', 'policy_config_sha256': canonical_hash(definition),
                                   'source_gate_sha256': row['references']['admission']['sha256']},
                    'clock': CLOCK, 'roles': ['trend'], 'limitations': sources['limitations'],
                    'preparation': 'quant_research_signal_runtime.adapter.prepare_trend_inputs',
                    'preparation_parameters': {'symbols': row['assets'], 'assets': row['assets'],
                        'window': row['window'], 'initial_cash': 100000., 'features': []}}
            cohorts[name] = {'view': {'references': row['references'], 'formats': trend_base.FORMATS,
                                     'limitations': sources['limitations']},
                             'specifications': {'candidate': spec}, 'base_accounts': {}}
        declaration = {'scope': {**SCOPE, 'concurrency': 1, 'process_tree_rss_bytes': 8*2**30,
                                 'budget_basis': 'User authorized 8 GiB, serial engineering accounts'},
                       'cohorts': cohorts, 'source_refs': [ref(root/'latest-market/preparation.json')],
                       'deployed_base': {'schema': 'trend_deployed_base_v1', 'manifest_ref': ref(output/'base.json')}}
        write_json(output/'declaration.json', declaration)
        frozen = trend_provider.freeze_declaration(declaration, workspace=Path.cwd(), destination=output/'provider')
        write_json(output/'providers.json', frozen)
        return {'status': 'frozen', 'cohorts': list(cohorts)}
    if refreeze:
        assert resume, 'runtime-only refreeze must prove no account replay'
        declaration = read_json(output/'declaration.json')
        frozen = trend_provider.freeze_declaration(declaration, workspace=Path.cwd(), destination=output/'provider-final')
        write_json(output/'providers-final.json', frozen)
    manifest = read_json(output/'base.json')
    frozen = read_json(output/('providers-final.json' if refreeze else 'providers.json'))
    cache, rows = RunStore(output/'accounts'), {}
    for name in ('cash_start_2026', 'continuous'):
        row = manifest['cohorts'][name]
        request = {'lane': trend_provider.LANE, 'window': row['window'], 'execution': {'initial_cash': 100000.},
                   'constraints': {'assets': row['assets'], 'max_gross': 1.}, 'mandate': {'purpose': 'engineering_fixture'}}
        with observe_process() as observation:
            p = prepare(frozen['providers'][name]['base'], request, Path.cwd(), role='deployed')
        write_json(output/(name+('-final-prepare.json' if refreeze else '-prepare.json')), observation)
        assert observation['peak_process_tree_rss_bytes'] <= 8*2**30 and not observation['observation_errors']
        for variant, (cost, delay) in trend_provider.VARIANTS.items():
            engine, targets, details = p['adapter'], p['targets'], p['details']
            identity = account_identity(engine, targets, details, cost=cost, delay=delay, withdrawal=False)
            account_id = canonical_hash(identity)
            if resume:
                def forbidden(*args, **kwargs):
                    raise AssertionError('resume must reuse the durable successful account')
                engine.replay = forbidden
            with observe_process() as measured:
                _, result = execute_account(engine, cache, cache, account_id, identity, targets, details,
                                             cost=cost, delay=delay, withdrawal=False)
            assert result['audit']['status'] == 'passed'
            assert measured['peak_process_tree_rss_bytes'] <= 8*2**30 and not measured['observation_errors']
            if resume:
                assert result['reused']
            rows[name+'/'+variant] = {'account': result, 'resources': measured}
            write_json(output/('resume-final.json' if refreeze else 'resume.json' if resume else 'accounts.json'), rows)
            print(json.dumps({'cohort': name, 'variant': variant, 'reused': result['reused'],
                              'seconds': measured['wall_seconds']}), flush=True)
    return {'status': 'passed', 'accounts': len(rows), 'resume': resume}


if __name__ == "__main__":
    import sys
    if len(sys.argv)==3 and sys.argv[1] in ('--latest-freeze', '--latest-run', '--latest-resume', '--latest-refreeze-resume'):
        print(json.dumps(latest_base(Path(sys.argv[2]), run=sys.argv[1]!='--latest-freeze',
                                    resume=sys.argv[1] in ('--latest-resume', '--latest-refreeze-resume'),
                                    refreeze=sys.argv[1]=='--latest-refreeze-resume')))
    elif len(sys.argv)==2:
        result=audit_saved_scans(Path(sys.argv[1]))
        print(json.dumps(result,ensure_ascii=False))
        if result['differences']:raise SystemExit(1)
    elif len(sys.argv)==4 and sys.argv[1]=='--extend':
        from quant_research_signal_runtime.trend_sources import extend_event_free_market
        result=extend_event_free_market(json.loads(Path(sys.argv[2]).read_bytes()), Path(sys.argv[3]))
        print(json.dumps({key:result[key] for key in ('symbols','parent_rows_unchanged','added_rows')},ensure_ascii=False))
    elif len(sys.argv)==5 and sys.argv[1]=="--account":
        result=audit_account(sys.argv[2],sys.argv[3],Path(sys.argv[4]))
        print(json.dumps({k:v for k,v in result.items() if k not in {"audit","source_refs","code_files","comparisons"}},ensure_ascii=False))
        if result["status"]!="passed":raise SystemExit(1)
    else:
        raise SystemExit("usage: test_trend_deployed.py NAS_SCAN_JSON | --account COHORT VARIANT NAS_DIR")
