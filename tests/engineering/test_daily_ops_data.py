"""Run inside the data runtime. Real shell orchestration, isolated filesystem and stub providers."""
import json
import os
from pathlib import Path
import subprocess
import sys

import pytest


OPS = Path(__file__).resolve().parents[2] / "ops/daily"
pytestmark = pytest.mark.skipif(sys.platform != "linux", reason="Bash data runtime")


@pytest.fixture
def runtime(tmp_path):
    for name in ("daily_mysql_refresh/etf_trend_refresh_validation_test.json",
                 "bank_stock_data_ingestion/bank_stock_backfill_validation_test.json"):
        path = tmp_path / "results" / name
        path.parent.mkdir(parents=True)
        path.write_text('{"expected_trade_date":"20261120"}')
    stub = tmp_path / "conda"
    stub.write_text(f"#!{sys.executable}\n" + """
import json, os, sys
with open('calls.jsonl', 'a') as stream:
    stream.write(json.dumps(sys.argv[1:]) + '\\n')
sys.exit(int(os.environ.get('FAIL_MODULE') in sys.argv))
""")
    stub.chmod(0o700)
    return {**os.environ, "BACKTESTING_ROOT": str(tmp_path), "CONDA_BIN": str(stub),
            "CONDA_PYTHON": sys.executable}


@pytest.mark.parametrize("fail", [False, True])
def test_refresh_publication_order(tmp_path, runtime, fail):
    if fail:
        runtime["FAIL_MODULE"] = "scripts.ops.daily_signal_strategy_data_dependencies"
    result = subprocess.run(["bash", OPS / "refresh.sh", "--date", "20261120"], env=runtime)
    assert (result.returncode == 0) == (not fail)
    calls = [json.loads(line) for line in (tmp_path / "calls.jsonl").read_text().splitlines()]
    modules = [args[args.index("-m") + 1].split(".")[-1] for args in calls]
    assert modules[:4] == ["refresh_etf_trend_tushare_to_mysql", "backfill_bank_strategy_tushare_to_mysql",
                           "refresh_bank_macro_rate_tushare_to_mysql", "daily_signal_strategy_data_dependencies"]
    assert "--atomic-ready" in calls[3]
    assert modules[4:] == ([] if fail else ["write_daily_signal_ready_artifact", "write_daily_signal_ready_artifact",
                                             "check_daily_signal_ready_batch", "refresh_bank_macro_regime_tushare_to_mysql",
                                             "send_mysql_refresh_feishu"])


def test_pcf_keeps_all_current_sse_and_mysql(tmp_path, runtime):
    subprocess.run(["bash", OPS / "pcf.sh"], env=runtime, check=True)
    args = json.loads((tmp_path / "calls.jsonl").read_text())
    assert "--all-current-sse" in args and "--write-mysql" in args
