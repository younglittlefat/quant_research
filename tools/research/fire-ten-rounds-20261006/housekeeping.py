"""Verify the authorized final preservation of this series' parent worktree.

Run before/after from main only after completion.json is merged. Moving the
directory and guarded Git pruning remain explicit native PowerShell operations.
"""
import argparse
from datetime import datetime, timezone
import os
from pathlib import Path
import stat
import subprocess

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import file_hash, read_json, write_json
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity.session import reference

ROOT = Path(__file__).resolve().parents[3]
NAME = "fire-ten-rounds-20261006"
LANE = "bank_fire_cashflow"
REPORT = ROOT / "reports" / NAME
SOURCE = Path("D:/git/quant-research-fire-ten-parent-20261006")
CLEANUP = Path("D:/quant-research-cleanup/20261006/fire-ten-rounds")
DESTINATION = CLEANUP / SOURCE.name
INVENTORY = CLEANUP / "parent-worktree-inventory.json"
BEFORE = CLEANUP / "parent-worktree-before.json"


def git(*args, root=ROOT):
    return subprocess.check_output(["git", "-C", str(root), *args], text=True).strip()


def inventory(folder):
    """Hash ordinary files without following Windows junctions or symlinks."""
    files, reparse = [], []
    stack = [folder]
    while stack:
        directory = stack.pop()
        for entry in sorted(os.scandir(directory), key=lambda item: item.name):
            path = Path(entry.path)
            relative = path.relative_to(folder).as_posix()
            info = entry.stat(follow_symlinks=False)
            attributes = getattr(info, "st_file_attributes", 0)
            if attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT or entry.is_symlink():
                reparse.append({"path": relative, "target": os.readlink(path), "attributes": attributes})
            elif entry.is_dir(follow_symlinks=False):
                stack.append(path)
            elif entry.is_file(follow_symlinks=False):
                files.append({"path": relative, "bytes": info.st_size, "sha256": file_hash(path)})
            else:
                raise RuntimeError("Unexpected file type: " + relative)
    return {"files": sorted(files, key=lambda item: item["path"]),
            "reparse_points": sorted(reparse, key=lambda item: item["path"])}


def main(phase):
    assert ROOT.resolve() == Path("D:/git/quant-research").resolve(), "Run final housekeeping from main"
    assert git("branch", "--show-current") == "main"
    assert DESTINATION.parent.resolve() == CLEANUP.resolve()
    assert SOURCE.parent.resolve() == Path("D:/git").resolve()
    completion = read_json(REPORT / "completion.json")
    assert completion["status"] == "completed" and completion["serial_research"]
    assert len(completion["accepted_research"]) == 10
    store = CentralStore()
    store.resolve(reference(REPORT / "completion.json")["sha256"])
    if phase == "before":
        assert SOURCE.is_dir() and not DESTINATION.exists()
        assert not INVENTORY.exists() and not BEFORE.exists()
        assert not git("status", "--porcelain", root=SOURCE)
        parent_commit = git("rev-parse", "HEAD", root=SOURCE)
        subprocess.run(["git", "-C", str(ROOT), "merge-base", "--is-ancestor", parent_commit, "main"], check=True)
        log_refs = [reference(path) for path in (SOURCE / 'artifacts' / NAME).rglob('*')
                    if path.is_file() and '__pycache__' not in path.parts]
        log_archive = store.archive_evidence(log_refs, ROOT)
        store.resolve_many(ref['sha256'] for ref in log_refs)
        listing = inventory(SOURCE)
        write_json(INVENTORY, {"source": str(SOURCE), "destination": str(DESTINATION), **listing})
        write_json(BEFORE, {"status": "verified_for_preserving_move", "source": str(SOURCE),
                           "destination": str(DESTINATION), "parent_commit": parent_commit,
                           "regular_files": len(listing["files"]), "reparse_points": len(listing["reparse_points"]),
                           "parent_artifact_refs": log_refs, "parent_artifact_archive": log_archive,
                           "inventory_ref": reference(INVENTORY), "completion_ref": reference(REPORT / "completion.json"),
                           "observed_at": datetime.now(timezone.utc).isoformat()})
        refs = [reference(INVENTORY), reference(BEFORE)]
        store.archive_evidence(refs, ROOT)
        store.resolve_many(ref["sha256"] for ref in refs)
        print("Parent worktree inventory archived; ready for checked native preservation", flush=True)
        return
    assert phase == "after"
    assert not SOURCE.exists() and DESTINATION.is_dir()
    assert not (REPORT / "housekeeping.json").exists() and not (REPORT / "cleanup.md").exists()
    before = read_json(BEFORE)
    recorded = read_json(INVENTORY)
    assert reference(INVENTORY)["sha256"] == before["inventory_ref"]["sha256"]
    actual = inventory(DESTINATION)
    assert actual["files"] == recorded["files"]
    assert actual["reparse_points"] == recorded["reparse_points"]
    worktrees = git("worktree", "list", "--porcelain")
    assert "quant-research-fire-ten-20261006-" not in worktrees
    assert "quant-research-r3-acceptance" in worktrees
    for row in completion["accepted_research"]:
        assert not Path(row["worktree"]).exists() and Path(row["preserved_destination"]).is_dir()
        store.resolve(row["closeout_ref"]["sha256"])
    ledger = MySQLResearchLedger(LANE, workspace=ROOT)
    state = ledger.status()["state"]
    assert not state["lease"] and not any(trial["status"] in ("planned", "running", "retryable") for trial in state["trials"].values())
    preflight = ledger.preflight()
    assert preflight["status"] == "passed"
    scheduler = file_hash(Path("D:/git/backtesting/config/local/daily_signal_scheduler.yaml"))
    assert scheduler == completion["production_scheduler_sha256"]
    store.resolve(completion["bundle"]["sha256"])
    store.resolve(completion["final_clock_ref"]["sha256"])
    refs = [reference(INVENTORY), reference(BEFORE), reference(REPORT / "completion.json")]
    refs += before['parent_artifact_refs']
    store.resolve_many(ref["sha256"] for ref in refs)
    result = {"status": "completed", "observed_at": datetime.now(timezone.utc).isoformat(),
              "source": str(SOURCE), "preserved_destination": str(DESTINATION),
              "regular_files": len(actual["files"]), "reparse_points": len(actual["reparse_points"]),
              "all_regular_file_hashes_match": True, "all_reparse_targets_match": True,
              "files_deleted": 0, "main_before_housekeeping_commit": git("rev-parse", "HEAD"),
              "preservation_refs": refs, "worktrees_after": worktrees, "preflight": preflight,
              "handoff": ledger.handoff(compact=True), "NAS_readback": True,
              "production_scheduler_sha256": scheduler,
              "scope": "Only this series' eleven worktrees were preserved and unregistered. Shared sources, historical dependencies and other research worktrees were not moved."}
    write_json(REPORT / "housekeeping.json", result)
    (REPORT / "cleanup.md").write_text(f'''# FIRE十轮临时工作区保全

十个子研究工作区及父汇总工作区均已整体移入`{CLEANUP.as_posix()}`，按原目录名保留，可由用户自行删除。研究原件、失败与更正、代码、账户、各轮结案及父总表已先通过NAS归档和异目录回读；未删除正式账户、共享长期来源、Round3历史依赖或其他任务工作区。文件删除数为0，不据此宣称执行零错误。

各子目录的路径映射与迁移后核验见`receipts/round-01`至`round-10/retirement.json`。父目录从`{SOURCE.as_posix()}`移至`{DESTINATION.as_posix()}`；{len(actual["files"])}份普通文件SHA全部相符，{len(actual["reparse_points"])}个链接目标保持。清单与迁移前回执均已NAS保存，引用见[最终清理回执](housekeeping.json)。Git仅撤销已迁移工作区的过期登记，源分支及提交仍在。

父目录撤销后，从main执行FIRE预检通过，无lease或pending；十轮completed状态保持，生产调度文件SHA未变。详细研究、更正、原始计时缺口和资格限制见[研究总入口](README.md)及[完成回执](completion.json)。父汇总计时在最终验证和归档后封存，此后提交与搬移不伪装进已封存时段。
''', encoding="utf-8")
    refs += [reference(REPORT / "housekeeping.json"), reference(REPORT / "cleanup.md")]
    store.archive_evidence(refs, ROOT)
    store.resolve_many(ref["sha256"] for ref in refs)
    print("Final parent preservation hashes, main preflight and NAS readback passed", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("phase", choices=["before", "after"])
    main(parser.parse_args().phase)
