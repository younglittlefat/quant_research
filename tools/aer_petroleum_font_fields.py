"""Source106 full-scope caller; shared parser preserves prior104 and105 values."""
from aer_petroleum_flow_repair_fields import main
from pathlib import Path

if __name__ == '__main__':
    root = Path(__file__).resolve().parents[1]
    main(output=root/'artifacts/aer-petroleum-font-repair-input-v1',
        discovery=root/'artifacts/aer-petroleum-font-repair-discovery-v1', previous105=True)
