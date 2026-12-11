"""Prepare local repair-only audit and review scripts without altering originals."""
from pathlib import Path
import shutil

root = Path.cwd().resolve()
run = "research-d3d9395c5cd140eb8cfba68941b49a0e"
code = root / "tools/research" / run
art = root / "artifacts/research-sessions" / run
original = art / "candidates/AER243-04"
repair = art / "candidates/AER243-04-R1"
for name in ("target-probe.json", "target-receipt-information.parquet"):
    assert not (repair / name).exists()
    shutil.copyfile(original / name, repair / name)
for source_name, target_name in (
    ("mechanism_audit.py", "mechanism_audit_repair04.py"),
    ("analyze.py", "analyze_repair04.py"),
    ("review.py", "review_repair04.py"),
):
    source = (code / source_name).read_text(encoding="utf-8")
    target = code / target_name
    assert not target.exists()
    if source_name == "mechanism_audit.py":
        before = "definition = read_json(ART / 'active-designs.json')['definitions'][int(sys.argv[1]) - 1]"
        after = (
            "definition = read_json(ART / 'active-designs.json')['definitions'][3].copy()\n"
            "definition['item_id'] = 'AER243-04-R1'"
        )
        assert source.count(before) == 1
        source = source.replace(before, after)
    else:
        before = "d = read_json(ART / 'active-designs.json')['definitions'][int(sys.argv[1]) - 1]"
        if source_name == "review.py":
            before = " d=read_json(ART/'active-designs.json')['definitions'][int(index)-1]"
            after = (
                " d=read_json(ART/'active-designs.json')['definitions'][3].copy();"
                "d['item_id']='AER243-04-R1';"
                "d['trial_id']='AER243-EQUITY_SHOCK_DURATION-DEVELOPMENT-REPAIR1';"
                "d['name']+='（关联实施声明修订）'"
            )
            assert source.count(before) == 1
            source = source.replace(before, after)
            source = source.replace(
                "d['item_id'] in ('AER243-01','AER243-04')",
                "d['item_id'] in ('AER243-01','AER243-04','AER243-04-R1')",
            )
            source = source.replace(
                "classification=('variant' if d['allocation'] in ('historical_improvement','flexible_variant') else 'new')",
                "classification='variant'",
            )
            source = source.replace(
                "history=d['history']",
                "history=d['history']+' Linked post-exposure matched 511260 holding-only declaration repair; original seven-account failure remains blocked.'",
            )
        else:
            before = "d = read_json(ART / 'active-designs.json')['definitions'][int(sys.argv[1]) - 1]"
            after = (
                "d = read_json(ART / 'active-designs.json')['definitions'][3].copy()\n"
                "d['item_id'] = 'AER243-04-R1'\n"
                "d['trial_id'] = 'AER243-EQUITY_SHOCK_DURATION-DEVELOPMENT-REPAIR1'"
            )
            assert source.count(before) == 1
            source = source.replace(before, after)
            source = source.replace(
                "if d['item_id'] in ('AER243-01', 'AER243-04'):",
                "if d['item_id'] in ('AER243-01', 'AER243-04', 'AER243-04-R1'):",
            )
            source = source.replace(
                "matched_old = next(x for x in sr['rows'] if x['candidate'] == d['item_id'])",
                "matched_old = next(x for x in sr['rows'] if x['candidate'] == 'AER243-04')",
            )
        assert source != (code / source_name).read_text(encoding="utf-8")
    target.write_text(source, encoding="utf-8")
print("repair audit/review scripts and immutable target inputs prepared")
