"""Prepare blind ETF targets with the installed trend or AER native order contract."""
from hashlib import sha256
import json
from pathlib import Path

from ops.backtest_service.admit_research_orders import immutable, publish_spec, reference, store_for
from ops.backtest_service.dynamic_etf_round import RoundInputs
from ops.backtest_service.dynamic_trend_orders import form_dynamic_study
from quant_research_blind_oracle.adapters.market import verified
from quant_research_blind_oracle.adapters.trend_etf import ETF
from quant_research_signal_runtime.dynamic_stock_execution import file_reference
from quant_research_signal_runtime.dynamic_etf_execution import pack_market
from quant_research.core.experiment import canonical_hash

# R89 adjudicated ETF prices, action terms and opening suspensions.
MARKET = "85c8253dd4b5af7e36b7f180fbe7a74899add95ff67e8798cbf64aa3d4d7b3ae"


class EngineeringInputs:
    def __init__(self, root):
        self.root, self.paths = root, {}

    def save(self, name, value):
        path = self.root / (name+".json")
        immutable(path, value)
        return self.pin(path)

    def pin(self, path):
        ref = reference(path)
        self.paths[ref["sha256"]] = path
        return ref

    def resolve(self, ref):
        path = self.paths.get(ref["sha256"])
        if path is None:
            path = verified(ref["sha256"])
        if path.stat().st_size != ref["bytes"]:
            raise ValueError("Frozen ETF reference differs")
        return path


def prepare_etf(client, folder, campaign, targets, *, vault=None):
    binary = client.release/"qr-backtest.exe"
    if file_reference(binary)["sha256"] != client.settings["build_sha256"]:
        raise ValueError("Installed Rust build differs")
    inputs = EngineeringInputs(folder)
    store = store_for(client.settings)
    task = "blind-eng-"+sha256(campaign.encode()).hexdigest()[:20]
    cohort = "blind_vault"
    market = json.loads(verified(MARKET).read_bytes())
    if market["packet"]["sha256"] != ETF:
        raise ValueError("Wrong frozen ETF packet")
    market.update(sessions=list(targets.returns.index), empty_account_quote_symbol="510050.SH")
    with store.batch_connections(), store.verified_cas_scope():
        if targets.adapter.name == "aer_etf":
            from .aer_orders import form_aer
            study, proof, cutoff, rows = form_aer(inputs, store, binary, task, market, targets, vault)
        else:
            step = targets.construction["rebalance_step"]
            base = "base-"+str(step)
            grids = {"candidate":targets.grid, base:targets.base, "neighbor":targets.neighbor}
            groups = [["candidate"], [base], ["neighbor"]]
            protocol = dict(task_id=task, source_sha256=ETF, passives=["base"], grids=[step],
                            candidate_ids=groups[0], direct_controls=groups[2], construction=targets.construction)
            strategy = inputs.save("strategy", dict(schema="dynamic_etf_formed_trend_v1", candidate_id="candidate",
                      candidates={"candidate":"candidate"}, controls={"candidate":["neighbor"]},
                      roles={r:r for r in grids}, protocol_ref=inputs.save("protocol",protocol)))
            spec = dict(round_id="blind-etf", task_id=task)
            study_ref = RoundInputs.study(inputs,spec,cohort,strategy,inputs.save("market",market),grids,groups)
            path = inputs.resolve(study_ref)
            study = json.loads(path.read_bytes())
            files = set(inputs.paths.values())
            # Reuse only external source objects staged by this session in this destination.
            # Recheck the live catalog and object bytes; locally formed files still go through admission.
            destination = (str(store.archive_root), store.prefix)
            staged = targets.cache.get("etf_source_objects", {}).get(destination, {})
            resolved = store.resolve_many(staged, expected_sizes=staged, io_workers=4) if staged else {}
            external = {}
            def resolve(ref):
                digest = ref["sha256"]
                if digest in resolved and digest not in inputs.paths and staged[digest] == ref["bytes"]:
                    return resolved[digest]
                path = inputs.resolve(ref)
                files.add(path)
                if digest not in inputs.paths:
                    external[digest] = ref["bytes"]
                return path
            market_sha = canonical_hash(market)
            def pack(*args, scopes, cash_scopes):
                key = (market_sha, tuple(sorted((r, tuple(sorted(v))) for r, v in scopes.items())),
                       tuple(sorted(cash_scopes)))
                if targets.cache.get("etf_pack_key") != key:
                    targets.cache["etf_pack"] = pack_market(*args, scopes=scopes, cash_scopes=cash_scopes)
                    targets.cache["etf_pack_key"] = key
                return targets.cache["etf_pack"]
            study, proof, cutoff, rows = form_dynamic_study(
                study,json.loads(resolve(strategy).read_bytes()),study["accounts"],path,resolve,files,
                store,folder/"formation",binary,None,market_packer=pack,io_workers=4)
            targets.cache["etf_source_objects"] = {destination: staged | external}
    admission = {k:study[k] for k in ("task_id","lane","formation_contract","strategy_ref","market_ref",
                                        "source_execution","accounts") if k in study}
    trial = "blind-etf-"+proof["sha256"][:40]
    admission.update(schema="qr-research-order-admission-v2", principal="research", trial_id=trial,
                     build_sha256=client.settings["build_sha256"], formation_ref=proof,
                     clock=dict(information_cutoff=cutoff,execution_phase="open",timezone="Asia/Shanghai"))
    return publish_spec(client.release,folder,admission,rows)
