"""One serial read-only book analysis process, no account replay."""
import argparse
import review,book_checks,book_diagnostics,reserve_semantics,company_action_note_v2,issuer_holding_probe
p=argparse.ArgumentParser();p.add_argument('item');x=p.parse_args()
review.prepare(x.item)
for module in (book_checks,book_diagnostics,reserve_semantics,company_action_note_v2,issuer_holding_probe):module.main(x.item)
print(x.item,'alloriginalbook reviewproofs ready',flush=True)
