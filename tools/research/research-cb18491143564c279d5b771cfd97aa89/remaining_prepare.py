import book_checks,review,book_diagnostics,reserve_semantics
for i in range(2,6):
    item=f'FIRE72-{i:02}';book_checks.main(item);review.prepare(item);book_diagnostics.main(item);reserve_semantics.main(item)
print('All remaining4 original accounts/economicmetrics/participation/source/reserve diagnostics prepared',flush=True)
