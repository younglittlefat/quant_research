"""Serial read-only economic accounting and frozen participation checks."""
import argparse
import book_checks,review,reserve_semantics,book_diagnostics
import selected_source_counts
from common import *
from quant_research.adapters.storage import read_json
p=argparse.ArgumentParser();p.add_argument('item');x=p.parse_args()
book_checks.main(x.item);review.prepare(x.item);reserve_semantics.main(x.item);book_diagnostics.main(x.item);selected_source_counts.main(x.item)
z=read_json(OUT/'analysis'/x.item/'source-diagnostic.json')
if any(t['zero_mark_codes']for t in z['roles'].values()):
    import company_action_note_v2,issuer_holding_probe
    company_action_note_v2.main(x.item);issuer_holding_probe.main(x.item)
print(x.item,'native rolebooks economic extraction complete; no account replay',flush=True)
