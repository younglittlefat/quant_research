"""Retrieve exact parent-read policy revision from the shared SHA store."""
from common import *
from quant_research.adapters.storage import file_hash,write_json
from quant_research.continuity.session import reference
import shutil
l=ledger();sha='3c3c07bce1dca8e1afe88a91bee562c5d74e94d40640e166752d892bb3b0dce5'
src=l.store.resolve(sha);assert file_hash(src)==sha
dst=OUT/'source-provenance/policy-before-metadata.py';shutil.copy2(src,dst);assert file_hash(dst)==sha
write_json(OUT/'policy-metadata-provenance.json',{'direction_review_ref':reference(dst),'final_policy_ref':reference(Path(__file__).with_name('policy.py')),'change':'Before freeze added source_dates and applicable maximum available metadata only; economic formulas,pools,ordering,weights unchanged; parent read both revisions before candidate accounts.'})
print('Original parent direction-read policy SHA preserved',flush=True)
