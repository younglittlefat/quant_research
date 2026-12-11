"""Read one completed native comparison only; no accounts computed."""
import argparse
import book_checks,book_diagnostics,reserve_semantics,review,mechanism_diagnostics
p=argparse.ArgumentParser();p.add_argument('item');x=p.parse_args()
book_checks.main(x.item)
book_diagnostics.main(x.item)
reserve_semantics.main(x.item)
mechanism_diagnostics.main(x.item)
review.prepare(x.item)
