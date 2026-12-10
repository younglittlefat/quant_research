"""PIT close features from the reconciled main-board projection of stock-source.zip."""
from functools import cached_property
from io import BytesIO
import json
from pathlib import Path
import re
from shutil import copyfile
from tempfile import TemporaryDirectory
from zipfile import ZipFile, is_zipfile

import pandas as pd

from quant_research_signal_runtime.dynamic_stock_round import projected_intervals
from .market import MarketAdapter, source_identity, verified, _verified
from ..schema import require

STOCK = "2cc6eb64fef6e5990c81ed652fcb07ada05ece163bd42aff78fcd0f6f5de1fb3"
SUPPLEMENT = "734c59bb1d1fa55c935c1829e332f58c53315da38b71cd29b124ff3743d84491"
HALTS_EARLY = "0ae9df6b44877fe32e633bfdf8e00eaf1b3d494626e3c9b20833d8a9da4aad6a"
HALTS = "e8bc7c829e7711600b9073d67a6745dac71bb5254ca81ce0c31d52b3b895b359"


def main_directory(packet):
    rows = json.loads(packet.read("directory.json"))
    rows = projected_intervals([r for r in rows if r["identity_state"] == "reconciled"], ["main"])
    require(all(re.fullmatch(r"(?:60\d{4}\.SH|00\d{4}\.SZ)", r["ticker"]) for r in rows), "BOARD_DIFFERS")
    return {r["entity_id"]: r for r in rows}


class TrendMainboard(MarketAdapter):
    name = "trend_mainboard"
    tags = dict(asset_class="equity", market="cn_a_main", universe_type="cross_sectional")

    def __init__(self, supplement_ref: str | None = None):
        super().__init__()
        self.supplement_ref = supplement_ref

    @cached_property
    def supplement(self):
        ref = self.supplement_ref
        path = verified(ref) if re.fullmatch("[0-9a-f]{64}", ref) else Path(ref)
        if is_zipfile(path):
            return path
        member = json.loads(path.read_bytes())["zip_object"]
        packet = verified(member["sha256"])
        require(packet.stat().st_size == member["byte_size"], "SOURCE_DIFFERS")
        return packet

    def stock_path(self):
        source = verified(STOCK)
        if not str(source).startswith("\\\\"):
            return source
        if getattr(self._session, "source_path", None) != source:
            directory = TemporaryDirectory()
            path = Path(directory.name) / "stock-source.zip"
            copyfile(source, path)
            path.chmod(0o400)
            stat = path.stat()
            _verified(path, STOCK, stat.st_mtime_ns, stat.st_size)
            self._session.source_dir, self._session.source_path = directory, source
        path = Path(self._session.source_dir.name) / "stock-source.zip"
        stat = path.stat()
        return _verified(path, STOCK, stat.st_mtime_ns, stat.st_size)

    def packets(self, early):
        return ([self.supplement] if early and self.supplement_ref else []) + [self.stock_path()]

    @property
    def early_view(self):
        if not self.supplement_ref:
            return "original"
        path = self.supplement
        stat = path.stat()
        _verified(path, SUPPLEMENT, stat.st_mtime_ns, stat.st_size)
        return SUPPLEMENT

    def symbols(self, vault):
        names = set()
        for path in self.packets(vault.name == "V3-Early"):
            with ZipFile(path) as packet:
                names.update(main_directory(packet))
        return tuple(sorted(names))

    def panel_sources(self, vault):
        if type(self) is TrendMainboard and "bars" not in vars(self) and "symbols" not in vars(self):
            sources = [source_identity(STOCK), source_identity(HALTS)]
            if vault.name == "V3-Early" and self.supplement_ref:
                sources.extend([source_identity(self.early_view, self.supplement), source_identity(HALTS_EARLY)])
            return sources

    def bars(self, entities, start, end):
        numeric = ("price","size","amount","open","high","low","close","pre_close","factor")
        names = (*numeric, "halted","up","down","tradable")
        rulings = [(HALTS, STOCK)]
        frames = {k: [] for k in names}
        for path in self.packets(start < "2014-01-02"):
            with ZipFile(path) as packet:
                directory = main_directory(packet)
                calendar = pd.read_parquet(BytesIO(packet.read("pool_width.parquet")), columns=["trade_date"])
                days = pd.to_datetime(calendar.trade_date).dt.strftime("%Y-%m-%d").tolist()
                if start < "2014-01-02" and path == self.supplement:
                    rulings.append((HALTS_EARLY, self.early_view))
                    days = [d for d in days if d < "2014-01-02"]
                warm = [d for d in days if d < start][-64:]
                use = warm + [d for d in days if start <= d <= end]
                months = sorted({d[:7].replace("-", "") for d in use})
                for month in months:
                    cols = ["trade_date","entity_id","listed","close","adj_factor","vol","amount","circ_mv",
                            "open","high","low","pre_close","suspend_state","limit_state","limit_evidence","up_limit","down_limit"]
                    raw = pd.read_parquet(BytesIO(packet.read(f"market/{month}.parquet")), columns=cols)
                    raw = raw[raw.entity_id.isin(set(entities) & directory.keys()) & raw.listed].copy()
                    raw["trade_date"] = pd.to_datetime(raw.trade_date).dt.strftime("%Y-%m-%d")
                    known = raw.limit_state.eq("native") & raw.up_limit.notna() & raw.down_limit.notna()
                    exempt = raw.limit_state.eq("unrestricted") & raw.limit_evidence.isin(["ipo_first_five","winddown_first"])
                    raw = raw.assign(price=(raw.close * raw.adj_factor).where(raw.close.gt(0)),
                                     size=raw.circ_mv, halted=raw.suspend_state.eq("full_day"),
                                     up=known & raw.close.ge(raw.up_limit), down=known & raw.close.le(raw.down_limit),
                                     tradable=(known | exempt) & raw.close.gt(0) & raw.vol.gt(0)
                                     & raw.suspend_state.isin(["no_event","resumption"]))
                    quoted = raw.close.gt(0) & raw.vol.gt(0)
                    for k in ("open", "high", "low", "close", "pre_close"):
                        raw[k] = raw[k].where(quoted)
                    raw["factor"] = raw.adj_factor
                    days_in_month = [d for d in use if d[:7].replace("-", "") == month]
                    indexed = raw.set_index(["trade_date","entity_id"])
                    for name in names:
                        frame = indexed[name].unstack().reindex(index=days_in_month,columns=entities)
                        frames[name].append(frame.astype(float) if name in numeric else frame.eq(True))
        bars = {name: pd.concat(parts) for name,parts in frames.items()}
        intervals = []
        for ruling, source in rulings:
            adjudications = json.loads(verified(ruling).read_bytes())
            require(adjudications["source_sha256"] == source, "SOURCE_DIFFERS")
            intervals.extend(adjudications["halt_intervals"])
        for row in intervals:
            code = row["entity_id"]
            if code in entities and row["adjudication_status"]=="resolved" and row["proven_full_session_halt"]:
                require(row["known_at"] <= row["start_date"] <= row["end_date"], "INVALID_VAULT")
                during = slice(row["start_date"],row["end_date"])
                bars["halted"].loc[during,code] = True
                bars["tradable"].loc[during,code] = False
        return bars
