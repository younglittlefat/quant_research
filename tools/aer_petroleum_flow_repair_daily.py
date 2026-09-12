"""Source105 uses the same full daily/market gate with its own run identity."""
from pathlib import Path
from aer_petroleum_flow_daily import main

ROOT = Path(__file__).resolve().parents[1]

if __name__ == '__main__':
    main(output=ROOT/'artifacts/aer-petroleum-flow-repair-input-v1', trial_id='AER-PETROLEUM-FLOW-REPAIR-105')
