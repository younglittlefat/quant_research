"""Run inside the production WSL interpreter; all data access is read-only."""
import os
import sys
from pathlib import Path

import pymysql


def check(job):
    root = Path(os.environ["BACKTESTING_ROOT"]).resolve()
    if root != Path.cwd():
        raise RuntimeError("Unexpected worker directory")
    sys.path.insert(0, str(root))
    env = os.environ
    with pymysql.connect(host=env["MYSQL_HOST"], port=int(env["MYSQL_PORT"]), user=env["MYSQL_USER"],
                         password=env["MYSQL_PASSWORD"], database=env["MYSQL_DATABASE"], connect_timeout=8) as conn:
        with conn.cursor() as cursor:
            cursor.execute("SELECT 1")
            if cursor.fetchone() != (1,):
                raise RuntimeError("Database preflight failed")
    if job == "refresh":
        from scripts.data.refresh_etf_trend_tushare_to_mysql import _load_token

        if not _load_token(root):
            raise RuntimeError("Missing Tushare credential")
    elif job == "pcf":
        from scripts.research.trend_following.inventory.trend_forward_pcf_vendor_source_ops_audit import run_current_pcf_capture

        result = run_current_pcf_capture(fund_codes=["510300"], all_current_sse=False, max_funds=1,
                                         list_page_size=1, timeout=20, write_mysql=False, sample_rows=0)
        count = result["total_component_rows"]
        print(f"510300 read-only PCF sample: {count} components")
        if not count:
            raise RuntimeError("Empty PCF sample")
    else:
        raise ValueError(job)


if __name__ == "__main__":
    check(sys.argv[1])
