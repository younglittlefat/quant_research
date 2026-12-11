"""Copy and adapt the prior private freeze helper before any AER232 target/return probe."""
from pathlib import Path
import re

ROOT = Path("D:/git/quant-research-aer-ten-20260930-08")
OLD = "research-b6236fd1897e41b797c8c23148980d9f"
NEW = "research-725ec2dc664145598be516f7f71d94b5"
src = ROOT / "tools/research" / OLD / "freeze.py"
dst = ROOT / "tools/research" / NEW / "freeze.py"
assert not dst.exists()
b = src.read_bytes().replace(OLD.encode(), NEW.encode()).replace(b"AER231", b"AER232")
b = re.sub(rb"SEARCH_INDEX = \{.*?\}\r?\n", b"""SEARCH_INDEX = {'gold_hedge_efficacy': 2, 'duration_loss_defense': 3,
                'producer_pair_reversion': 5, 'style_volatility_regime': 4,
                'turnover_capitulation': 2}
""", b, count=1, flags=re.S)
b = b.replace(b"ten selected source carriers", b"nine selected source carriers")
b = b.replace(b"For item04, retained raw_amount", b"For item05, retained raw_amount")
b = b.replace(b"Item04 two raw_amount series full and positive.", b"Item05 CN raw_amount series full and positive.")
b = b.replace(b"'item04 raw secondary ETF amount'", b"'item05 raw secondary ETF amount'")
b = b.replace(b"== {'159919.SZ', '159922.SZ'}", b"== {'159919.SZ'}")
b = b.replace(b"ten selected ETF", b"nine selected ETF")
dst.write_bytes(b)
print(dst)
