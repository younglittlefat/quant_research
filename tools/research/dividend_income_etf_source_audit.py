"""Read issuer ETF notices for auditable cash-event discovery.

Discovery uses the public Eastmoney index. Numeric evidence comes from each
issuer's published notice. This tool emits document extractions for review;
its output is not a normalized account input.
"""
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from pathlib import Path
import argparse
import json
import re

import fitz
import requests


INDEX = "https://api.fund.eastmoney.com/f10/JJGG"
PDF = "https://pdf.dfcfw.com/pdf/H2_{document_id}_1.pdf"
HEADERS = {"Referer": "https://fundf10.eastmoney.com/", "User-Agent": "Mozilla/5.0"}
DATE = r"(20\d{2})\s*年\s*(\d{1,2})\s*月\s*(\d{1,2})\s*日"
AMOUNT = re.compile(r"本次(?:基金)?分红方案.{0,120}?(\d+\.\d+)", re.S)
SOURCE_UNIT = re.compile(r"元\s*(?:\d+\.\d+\s*)?[/／]\s*10\s*(?:\d+\.\d+\s*)?份")


def index(code, start, cutoff):
    result = []
    params = {"fundcode": code.split(".")[0], "pageSize": 100, "type": 2}
    page = 1
    while True:
        response = requests.get(INDEX, params={**params, "pageIndex": page}, headers=HEADERS, timeout=12)
        response.raise_for_status()
        document = response.json()
        if document["ErrCode"] != 0:
            raise ValueError(f"{code}: announcement index returned {document['ErrMsg']}")
        entries = document["Data"]
        result.extend({"ts_code": code, "index_date": e["PUBLISHDATEDesc"],
                       "title": e["TITLE"], "document_id": e["ID"]}
                      for e in entries if start <= e["PUBLISHDATEDesc"] <= cutoff)
        if page * document["PageSize"] >= document["TotalCount"] or not entries:
            return result
        if entries[-1]["PUBLISHDATEDesc"] < start:
            return result
        page += 1


def dated_field(text, label):
    match = re.search(label + r"[：:\s]*" + DATE, text)
    return f"{match[1]}-{match[2].zfill(2)}-{match[3].zfill(2)}" if match else None


def extract(row):
    source = PDF.format(document_id=row["document_id"])
    result = {**row, "source_ref": source}
    try:
        response = requests.get(source, timeout=16)
        response.raise_for_status()
        raw = response.content
        with fitz.open(stream=raw, filetype="pdf") as document:
            pages = [page.get_text(sort=True) for page in document]
    except (requests.RequestException, RuntimeError) as exc:
        return {**result, "error": str(exc)}
    text = "\n".join(pages)
    amount = AMOUNT.search(text)
    amount_and_unit = text[amount.start():amount.start()+120] if amount else ""
    return {**result, "source_sha256": sha256(raw).hexdigest(), "source_bytes": len(raw), "pages": pages,
            "record_date": dated_field(text, r"权益登记日(?:2\b)?"), "ex_date": dated_field(text, "除息日"),
            "announced_cash_date": dated_field(text, "现金红利发放日"),
            "announcement_date": dated_field(text, "公告送出日期") or row["index_date"],
            "announced_cash_per_10_shares": amount[1] if amount and SOURCE_UNIT.search(amount_and_unit) else None}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--codes", nargs="+", required=True)
    parser.add_argument("--start", default="2016-01-01")
    parser.add_argument("--cutoff", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    with ThreadPoolExecutor(max_workers=8) as workers:
        rows = [row for group in workers.map(lambda code: index(code, args.start, args.cutoff), args.codes)
                for row in group]
        rows = list(workers.map(extract, rows))
    args.output.write_text(json.dumps(rows, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Extracted {len(rows)} filings from {len(args.codes)} searched securities; "
          f"{sum('error' in row for row in rows)} inaccessible.")


if __name__ == "__main__":
    main()
