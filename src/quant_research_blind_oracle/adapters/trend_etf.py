"""Exchange-listed fund panel, including closed funds and the frozen early limit proxies."""
from io import BytesIO, StringIO
import json
from collections import defaultdict
from zipfile import ZipFile

import pandas as pd

from quant_research.adapters.etf_source_capture import read_pages
from .market import MarketAdapter, source_identity, verified

ETF = "987da1b89c5035e95672e6fc120ba20dd46689c4a915435939d4212268a81bad"
OPENING = "0b9f08ae69ae87e62ca951080e7db9d7f42e9477e1eeec6306acd11327531cc9"


class TrendETF(MarketAdapter):
    name = "trend_etf"
    tags = dict(asset_class="etf", market="cn_etf", universe_type="cross_sectional")

    def panel_sources(self, vault):
        if type(self) is TrendETF and "bars" not in vars(self) and "symbols" not in vars(self):
            return source_identity(ETF), source_identity(OPENING)

    def symbols(self, vault):
        with ZipFile(verified(ETF)) as packet:
            return tuple(sorted(r["ts_code"] for r in json.loads(packet.read("directory.json"))))

    def bars(self, entities, start, end):
        full_halts = defaultdict(set)
        for code, day, status in json.loads(verified(OPENING).read_bytes()):
            if status == "full":
                full_halts[code].add(day.replace("-",""))
        with ZipFile(verified(ETF)) as packet:
            master = BytesIO(packet.read("raw/master.zip"))
            calendar = sorted(r["cal_date"] for p,rows in read_pages(master)
                              if p["api"] == "trade_cal" and p["params"]["exchange"] == "SSE" for r in rows)
            lo, hi = start.replace("-",""), end.replace("-","")
            days = [d for d in calendar if d < lo][-64:] + [d for d in calendar if lo <= d <= hi]
            directory = {r["ts_code"]:r for r in json.loads(packet.read("directory.json"))}
            names = ["price","amount","halted","up","down","tradable",
                     "open","high","low","close","pre_close","factor"]
            frames = {k: {} for k in names}
            for symbol in entities:
                tables = {k: [] for k in ("fund_daily","fund_adj","etf_limit")}
                for p, rows in read_pages(BytesIO(packet.read("raw/"+symbol+".zip"))):
                    if p["api"] in tables:
                        tables[p["api"]].extend(rows)
                def table(api, cols):
                    frame = pd.DataFrame(tables[api], columns=["trade_date", *cols]).set_index("trade_date")
                    return frame.reindex(days).astype(float)
                daily = table("fund_daily", ["close","vol","amount","open","high","low","pre_close"])
                factor = table("fund_adj", ["adj_factor"]).adj_factor
                limits = table("etf_limit", ["up_limit","down_limit"])
                proxy = "proxy/"+symbol+".csv"
                if proxy in packet.NameToInfo:
                    early = pd.read_csv(StringIO(packet.read(proxy).decode()), dtype={"trade_date":str}).set_index("trade_date")
                    limits = limits.fillna(early.reindex(days)[limits.columns])
                r = directory[symbol]
                listed = (daily.index >= (r["list_date"] or "99999999")) & (daily.index < (r["delist_date"] or "99999999"))
                traded = daily.vol.gt(0) & daily.close.gt(0) & listed
                values = (daily.close.where(traded)*factor, daily.amount.where(traded),
                          listed & (daily.vol.eq(0) | daily.index.isin(full_halts[symbol])), traded & daily.close.ge(limits.up_limit),
                          traded & daily.close.le(limits.down_limit), traded & limits.notna().all(axis=1),
                          *(daily[k].where(traded) for k in ("open","high","low","close","pre_close")), factor)
                for k, col in zip(names, values):
                    frames[k][symbol] = col.to_numpy()
        index = pd.to_datetime(days).strftime("%Y-%m-%d")
        return {k: pd.DataFrame(v, index=index) for k,v in frames.items()}
