from pathlib import Path
import importlib.util
from quant_research.continuity.central_ledger import MySQLResearchLedger
ROOT=Path(__file__).resolve().parents[3]
RUN='research-8f71cf0e948e4323b0b41952c98a1ba6'
OUT=ROOT/'artifacts/research-sessions'/RUN
REPORT=ROOT/'reports'/RUN
SNAPSHOTS=Path('D:/bt_shared_data/quant_research/round5-fire-snapshots-v3')
REPORT.mkdir(parents=True,exist_ok=True)
def module(name,path):
    spec=importlib.util.spec_from_file_location(name,path)
    m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);return m
def ledger():return MySQLResearchLedger('bank_fire_cashflow',workspace=ROOT)
old=module('fire68_source77',ROOT/'tools/research/research-c5ede6d6e26342ce89d883fe4368189f/policy.py')
