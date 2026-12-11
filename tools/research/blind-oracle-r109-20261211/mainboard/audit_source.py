"""Inspect previously inventoried tables, the current source catalog and named NAS roots."""
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re

from quant_research.adapters.central import CentralStore, artifact_file_identity


OUTPUT = Path("D:/quant-engineering/blind-oracle-r109-20261211/mainboard")
REPORT = Path("reports/blind-oracle-r109-20261211/mainboard")
PREP = Path("reports/blind-oracle-pre-r106-prep-20261210/pit-coverage-audit.json")
DIVIDEND = Path("reports/blind-oracle-r107-20261211/pit/evidence-ref.json")


def now():
    return datetime.now(timezone.utc).isoformat()


def save(path, data):
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False, default=str, allow_nan=False) + "\n", encoding="utf8")


def archive(path):
    store = CentralStore()
    ident = artifact_file_identity(path)
    with store.connection() as con, con.cursor() as cursor:
        cursor.execute("SHOW COLUMNS FROM qr_object")
        assert [r[0] for r in cursor.fetchall()] == ["sha256", "byte_size", "uri"]
    store.archive_evidence([dict(ident, path=str(path.resolve()))], path.resolve().parent)
    assert artifact_file_identity(store.resolve(ident["sha256"])) == ident
    return ident


def main():
    prior = json.loads(PREP.read_bytes())
    evidence = dict(started=now(), prior=artifact_file_identity(PREP), prior_finished=prior["audit_finished_utc"],
                    dividend_ref=artifact_file_identity(DIVIDEND), queries={})
    store = CentralStore()
    with store.connection() as con, con.cursor() as c:
        c.execute("START TRANSACTION READ ONLY")
        def query(key, sql):
            c.execute(sql)
            rows = c.fetchall()
            evidence["queries"][key] = dict(sql=sql, columns=[r[0] for r in c.description], rows=rows)
            return rows

        tables = query("tables", "SELECT table_name FROM information_schema.tables WHERE table_schema=DATABASE()")
        evidence["added_tables"] = sorted({r[0] for r in tables} - set(prior["scope"]["all_table_names"]))
        for name in ("catalog_counts", "catalog_packet_sources", "income_counterexample", "financial_mainboard_integrity"):
            rows = query(name, prior["integrity"][name]["sql"])
            if name == "catalog_packet_sources":
                evidence["added_named_packets"] = sorted(set(rows) - set(map(tuple, prior["integrity"][name]["rows"])))
        query("potential_filings", "SELECT source_path,sha256 FROM qr_source WHERE LOWER(source_path) REGEXP "
              "'cninfo|xbrl|quarterly.report|quarterly.filing|original.filing|profit.vintage|statement.vintage|original.disclosure|季报|定期报告|归母净利润|income.statement|/income/|上交所公告|深交所公告' ORDER BY source_path")
        query("column_candidates", "SELECT table_name, GROUP_CONCAT(column_name ORDER BY ordinal_position) "
              "FROM information_schema.columns WHERE table_schema=DATABASE() AND column_name IN "
              "('n_income_attr_p','first_publication','superseded_at','filing_id','f_ann_date','document_url','original_url') "
              "GROUP BY table_name HAVING SUM(column_name='n_income_attr_p')>0 OR SUM(column_name IN "
              "('first_publication','superseded_at','filing_id','document_url','original_url'))>0")
        query("updated_income", "SELECT COUNT(*),MAX(updated_at) FROM stock_income_statement WHERE updated_at >= '2026-12-10 15:49:52'")
    evidence["nas_directory_matches"] = {}
    for root in (store.archive_root, store.archive_root / "quant_research", store.archive_root / "quant_research/research"):
        children = list(root.iterdir())
        evidence["nas_directory_matches"][str(root)] = dict(count=len(children), matched=sorted(p.name for p in children if
            re.search("cninfo|xbrl|filing|季报|定期报告|statement|disclosure|fundamental|vintage", p.name, re.I)))
    evidence["finished"] = now()
    evidence["verified_all_window_coverage"] = None
    output = OUTPUT / "quarterly-filing-search.json"
    save(output, evidence)
    receipt = dict(finished=evidence["finished"], evidence=archive(output))
    save(REPORT / "source-search-ref.json", receipt)
    print(receipt)
    print({k: len(v["rows"]) for k, v in evidence["queries"].items()})
    print(evidence["added_tables"], evidence["added_named_packets"], evidence["nas_directory_matches"])


if __name__ == "__main__":
    main()
