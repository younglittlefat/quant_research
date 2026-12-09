import pytest

from quant_research.continuity import formed_service_delivery as delivery
from quant_research.core.experiment import EvidenceError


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
