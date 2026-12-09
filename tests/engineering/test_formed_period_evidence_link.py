import pytest
import json
from copy import deepcopy
from hashlib import sha256

from quant_research.continuity import formed_service_delivery as delivery
from quant_research.core.experiment import EvidenceError


def test_corrected_stock_protocol_keeps_the_admitted_terms(tmp_path):
    def store(name, value):
        path = tmp_path / name
        path.write_text(json.dumps(value), encoding="utf8")
        return {"path":str(path), "sha256":sha256(path.read_bytes()).hexdigest()}

    proposal = store("proposal", "frozen pair")
    period = dict(strategy_ids=["TS98-01"], cutoff="2026-12-07", as_of="2026-12-08",
                  calendar_ref={"sha256":"calendar"}, regimes={})
    common = dict(task_id="task", round_number=98, boards=["main"], periods={}, candidate_roles=["TS98-01"],
                  controls={"TS98-01":["TS98-01C"]}, base_roles=[], packet={}, build_sha256="rust", program={},
                  freeze_ts="freeze", prior_results_visible=[], require_passive_reuse=True, passive_references={},
                  action_adjudications_ref={}, halt_adjudications_ref={}, face_values_ref={}, full_physical_prefixes=True,
                  neighbor_cagr_floor=.25, independent_concentration_probe=True, incumbents={}, roles={"TS98-01":{
                      "parameters":{"hold_turnover_q":.8},"source_sha256":"old"}},
                  signals={"TS98-01":{"neighbors":{"lower":.75,"upper":.85}}})
    original = dict(common, proposal_ref=proposal, period_plan=period)
    orig_ref = store("original", original)
    period = dict(period, data_admission_refs=[orig_ref])
    corrected = deepcopy(dict(original, period_plan=period, revision={"original_protocol":orig_ref}))
    corrected["roles"]["TS98-01"]["source_sha256"] = "corrected"
    refs = dict(period_ref=store("period", period), protocol_ref=store("corrected", corrected),
                index_ref=store("studies", {}), event_ref=store("formation", {}))
    link = store("link", dict(schema="formed_period_evidence_link_v1", task_id="task", authorization="owner",
                 period_plan_ref=refs["period_ref"], protocol_ref=refs["protocol_ref"], study_index_ref=refs["index_ref"],
                 target_event_ref=refs["event_ref"], original_protocol_ref=orig_ref))
    delivery._period_link(link, tmp_path, period, corrected, **refs)
    for key, value in (("boards", ["all"]), ("freeze_ts", "later"), ("require_passive_reuse", False),
                       ("roles", {}), ("proposal_ref", store("other", "another proposal"))):
        with pytest.raises(EvidenceError):
            delivery._period_link(link, tmp_path, period, dict(corrected, **{key:value}), **refs)
    (tmp_path / "original").write_text("changed", encoding="utf8")
    with pytest.raises(EvidenceError):
        delivery._period_link(link, tmp_path, period, corrected, **refs)


def test_short_control_name_still_binds_the_complete_pair():
    row = "| **TS98-03 / 03C** | formula |"
    assert delivery._stock_pair_row(row, "TS98-03", ["TS98-03C"])
    assert not delivery._stock_pair_row(row, "TS98-03", ["TS97-03C"])
    assert not delivery._stock_pair_row(row.replace("/ 03C", "/ 04C"), "TS98-03", ["TS98-03C"])


def test_publication_link_binds_the_period_proposal_and_original_target_event(monkeypatch):
    proposal = {"path":"proposal.md","sha256":"1"*64}
    period = {"strategy_ids":["pair"],"cutoff":"2026-12-07","data_admission_refs":[proposal]}
    protocol = {"task_id":"round","period_plan":period,"candidate_roles":["pair"],"proposal_ref":proposal}
    refs = {k:{"path":k,"sha256":str(i)*64}
            for i,k in enumerate(("period_ref","protocol_ref","index_ref","event_ref"), 2)}
    link = dict(schema="formed_period_evidence_link_v1", task_id="round", authorization="owner",
                period_plan_ref=refs["period_ref"],protocol_ref=refs["protocol_ref"],
                study_index_ref=refs["index_ref"],target_event_ref=refs["event_ref"])
    monkeypatch.setattr(delivery, "document", lambda ref, workspace: link)
    delivery._period_link({}, None, period, protocol, **refs)
    for different_period, different_protocol, different_refs in [
        (dict(period,cutoff="2026-12-08"),protocol,refs),
        (period,dict(protocol,proposal_ref=dict(proposal,sha256="a"*64)),refs),
        (period,protocol,dict(refs,event_ref=refs["index_ref"])),
        (period,protocol,dict(refs,index_ref=refs["event_ref"])),
    ]:
        with pytest.raises(EvidenceError, match="publication link differs"):
            delivery._period_link({},None,different_period,different_protocol,**different_refs)
