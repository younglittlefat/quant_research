"""Source106 caller for the unchanged source104 daily and actual market gates."""
from aer_petroleum_flow_daily import main
from pathlib import Path

if __name__ == '__main__':
    main(output=Path(__file__).resolve().parents[1]/'artifacts/aer-petroleum-font-repair-input-v1',
        trial_id='AER-PETROLEUM-FONT-REPAIR-106')
