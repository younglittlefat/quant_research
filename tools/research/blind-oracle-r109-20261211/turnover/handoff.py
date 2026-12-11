"""Lock the predeclared top three and emit a recoverable table-by-table V1 handoff."""
import json
import shutil

from freeze import BASE, HERE, REPORT, ROOT, SCENARIOS, WORK, file_reference, load, now, reader_for, write
from v1 import MATRIX_REF, V1, put, stage
from freeze import store_for_archive


def main():
    store=store_for_archive()
    reader=reader_for(store)
    frozen,grids,verification=stage(reader)
    matrix_ref=load(MATRIX_REF)["plans"]
    matrix=reader.json(matrix_ref)
    reviews,refs={},{}
    for cid in sorted(frozen["candidates"]):
        refs[cid]=load(V1/cid/"verified-review-ref.json")
        reviews[cid]=reader.json(refs[cid]["review"])
        r=reviews[cid]
        assert r["definition_sha256"]==frozen["candidates"][cid]["definition_sha256"]
        assert set(r["stats"])==set(SCENARIOS)
        assert all(set(x)=={cid,"C03",BASE} for x in r["stats"].values())
    ranking=sorted(reviews,key=lambda c:(-reviews[c]["stats"]["normal"][c]["normalized_net_cagr"],
                                         reviews[c]["definition_sha256"]))
    lock_path=V1/"lock.json"
    lock=dict(schema="r109-c4-v1-finalist-lock",freeze=verification["freeze"],plans=matrix_ref,
              targets=verification["targets"],locked=ranking[:3],ranking=[dict(id=c,
                definition=reviews[c]["definition_sha256"],ordinary_net_cagr=reviews[c]["stats"]["normal"][c]["normalized_net_cagr"],
                review=refs[c]["review"],receipt=refs[c]["receipt"]) for c in ranking],
              exposure="contaminated_retest", other_window_reads=0)
    lock["locked_at"]=load(lock_path)["locked_at"] if lock_path.exists() else now()
    write(lock_path,lock)
    lock_ref=put(store,lock_path)
    write(REPORT/"v1-lock-ref.json",dict(lock=lock_ref,locked=ranking[:3]))
    print("lock",json.dumps(lock_ref),ranking,flush=True)
    cells=[]
    for row in matrix["cells"]:
        c,sc=row["stream"],row["scenario"]
        stats=reviews[c if c in reviews else ranking[0]]["stats"][sc][c]
        cells.append(dict(row,run_id=stats["run_id"],artifact=stats["artifact"],
                          computation_id=stats["computation_id"],table_refs=stats["table_refs"]))
    assert len(cells)==len({c["computation_id"] for c in cells})==21
    write(V1/"account-index.json",dict(cells=cells,plans=matrix_ref,lock=lock_ref))
    handoff=dict(lock=lock_ref,ranking=ranking,locked=ranking[:3],reviews=refs,account_index=put(store,V1/"account-index.json"),
                 freeze=verification["freeze"],stage1=load(REPORT/"evidence-ref.json")["bundle"],
                 formation_inputs=load(REPORT/"evidence-ref.json")["members"]["formation-input.json"],
                 v1_grids=verification["targets"],parent_ref=frozen["parent_ref"],market_ref=frozen["market_ref"],
                 prior_result_index=frozen["historical_accounts_ref"],plans=matrix_ref,
                 source=matrix["source"],role_map={c:{"candidate":c,"immediate":"C03","base":BASE} for c in ranking},
                 first_attempt=reader.json(matrix["source"])["failed_attempt"],initial_plan_ref=reader.json(matrix["source"])["previous_plans"],
                 stage1_clock=load(WORK/"v1-targets/formation-clock.json"),actual_new_ordinary_outcomes=5,
                 new_scenario_cells=15,reused_control_cells=6,role_comparisons=45,unpublished_failed_jobs=1,
                 table_references=sum(len(c["table_refs"]) for c in cells),service_build=frozen["historical_build"],
                 lock_basis="V1 original net CAGR descending, frozen economic definition digest ascending",
                 service_queue_wall_seconds=sum(r["timing"]["queue_seconds"] for r in refs.values()),
                 reported_worker_stages_seconds=sum(r["timing"]["reported_worker_seconds_sum"] for r in refs.values()),
                 next_owner="O1: three locked rules + original C03 + broad_liquid_20; Early, Recent and continuous")
    write(V1/"handoff.json",handoff)
    hand_ref=put(store,V1/"handoff.json")
    write(REPORT/"v1-handoff-ref.json",dict(handoff=hand_ref,lock=lock_ref,account_index=handoff["account_index"],locked=ranking[:3]))
    print("handoff",json.dumps(hand_ref),flush=True)


if __name__ == "__main__":
    main()
