"""Capture source-only annual cashflow financing and asset-disposal fields.

The existing secure token mechanism is reused. Raw provider replies are immutable.
This script does not calculate targets, accounts, or returns.
"""
from pathlib import Path
import hashlib
import json
import os
from urllib.request import Request, urlopen
from urllib.error import URLError

ROOT = Path(__file__).resolve().parents[3]
RUN = "research-31231ff314a84afaa4bb40fb610b9a4b"
OUT = ROOT / "artifacts/research-sessions" / RUN / "provider-cashcomponents"
FIELDS = (
    "ts_code,ann_date,f_ann_date,end_date,report_type,update_flag,comp_type,"
    "n_cashflow_act,im_net_cashflow_oper_act,net_profit,c_pay_acq_const_fiolta,"
    "c_pay_dist_dpcp_int_exp,incl_dvd_profit_paid_sc_ms,c_recp_cap_contrib,incl_cash_rec_saims,"
    "c_recp_return_invest,c_disp_withdrwl_invest,c_paid_invest,n_disp_subs_oth_biz,n_recp_disp_sobu,"
    "decr_def_inc_tax_assets,incr_def_inc_tax_liab,decr_inventories,decr_oper_payable,incr_oper_payable,"
    "loss_fv_chg,invest_loss,conv_debt_into_cap,fa_fnc_leases"
)
PERIODS = [f"{year}1231" for year in range(2019, 2025)]
PAGE_LIMIT = 2000
MAX_PAGES = 20


def token():
    t = os.environ.get("TUSHARE_TOKEN", "").strip()
    if not t:
        t = Path("D:/git/backtesting/doc/tushare_token.txt").read_text(encoding="utf-8").strip()
    return t


def call(period, offset):
    payload = {
        "api_name": "cashflow_vip", "token": token(),
        "params": {"period": period, "report_type": "1", "limit": PAGE_LIMIT, "offset": offset},
        "fields": FIELDS,
    }
    request = Request(
        "https://api.tushare.pro", data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json"}, method="POST",
    )
    with urlopen(request, timeout=60) as response:
        raw = response.read()
    return raw, json.loads(raw)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    result = {
        "kind": "source_only", "api_name": "cashflow_vip", "periods": PERIODS,
        "fields": FIELDS, "page_limit": PAGE_LIMIT,
        "targets_called": False, "accounts_called": False, "returns_seen": False,
        "pages": [], "errors": [],
    }
    try:
        for period in PERIODS:
            signatures = set()
            for page in range(MAX_PAGES):
                offset = page * PAGE_LIMIT
                path = OUT / f"cashflow_vip-{period}-{offset:05d}.json"
                if path.exists():
                    raw = path.read_bytes()
                    body = json.loads(raw)
                else:
                    try:
                        raw, body = call(period, offset)
                    except (URLError, TimeoutError) as exc:
                        result["errors"].append({"period": period, "offset": offset, "error": repr(exc)})
                        break
                    if body.get("code") != 0:
                        result["errors"].append({"period": period, "offset": offset,
                                                 "code": body.get("code"), "message": body.get("msg")})
                        break
                    path.write_bytes(raw)
                data = body.get("data") or {}
                fields = data.get("fields") or []
                items = data.get("items") or []
                signature = hashlib.sha256(json.dumps(items, sort_keys=True).encode()).hexdigest()
                if items and signature in signatures:
                    result["errors"].append({"period": period, "offset": offset,
                                             "error": "repeated page"})
                    break
                signatures.add(signature)
                result["pages"].append({
                    "period": period, "offset": offset, "rows": len(items),
                    "fields": fields, "path": str(path),
                    "sha256": hashlib.sha256(raw).hexdigest(),
                })
                print(period, offset, len(items), flush=True)
                if not items:
                    break
            else:
                result["errors"].append({"period": period, "error": "max pages without empty terminator"})
    finally:
        manifest = OUT.parent / "provider-cashcomponents-manifest.json"
        if manifest.exists():
            n = 2
            while (OUT.parent / f"provider-cashcomponents-manifest-v{n}.json").exists():
                n += 1
            manifest = OUT.parent / f"provider-cashcomponents-manifest-v{n}.json"
        manifest.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
        print({"manifest": str(manifest), "pages": len(result["pages"]),
               "errors": result["errors"]}, flush=True)
    if result["errors"]:
        raise RuntimeError("cashcomponents source capture incomplete")


if __name__ == "__main__":
    main()
