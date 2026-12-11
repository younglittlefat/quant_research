"""Freeze document-level ETF entitlements separately from the original supplier packet."""
import argparse
from datetime import date
from decimal import Decimal
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
from zipfile import ZipFile

from quant_research.adapters.central import CentralStore, artifact_file_identity
from quant_research.adapters.etf_source_capture import read_pages
from read_split_terms import read


def write(path, obj):
    raw = json.dumps(obj,ensure_ascii=False,sort_keys=True).encode()
    if path.exists() and path.read_bytes()!=raw:
        raise ValueError('existing evidence differs: '+str(path))
    path.write_bytes(raw)


def freeze(root, source):
    store = CentralStore()
    terms = read(root/'notices')
    terms.update(read(root/'additional-split-notices'))
    out = root/'split-rights'
    out.mkdir(exist_ok=True)
    inputs = {}
    for name in ('notices','additional-split-notices'):
        directory = root/name
        if not (directory/'artifact_bundle.json').exists():
            store.freeze_tree(directory)
        inputs[name] = artifact_file_identity(directory/'artifact_bundle.json')
    index = json.loads((root/'market-notice-index.json').read_bytes())
    write(out/'exchange-result-index.json',index)
    rows = []
    with ZipFile(store.resolve(source)) as packet:
        versions = json.loads(packet.read('metadata.json'))['source_versions']
        for key, documents in sorted(terms.items()):
            if not documents:
                continue
            symbol, supplier_day = key.split('-')
            result, = (d for d in documents if '结果' in d['title'])
            ratio, = result['stated_ratios']
            record, = {r for d in documents for r in d['record_dates']}
            rules = {d['rounding'] for d in documents if d['rounding']}
            if Decimal(ratio)%1:
                rounding, = rules
            else:
                rounding = 'exact_integer'
            raw = packet.read('raw/'+symbol+'.zip')
            if sha256(raw).hexdigest()!=versions[symbol+'.zip']['sha256']:
                raise ValueError('instrument packet differs')
            # Observed daily open is kept separate from the announced registration
            # date and is never used as the announcement's publication clock.
            first = min(r['trade_date'] for pg,data in read_pages(BytesIO(raw))
                        if pg['api']=='fund_daily' for r in data if r['trade_date']>record.replace('-','')
                        and r['open'] and r['open']>0 and r['vol'] and r['vol']>0)
            rows.append(dict(symbol=symbol,record_date=record,ratio=ratio,rounding=rounding,
                             first_observed_post_record_open=date.fromisoformat(
                                 f'{first[:4]}-{first[4:6]}-{first[6:]}').isoformat(),
                             supplier_factor_date=supplier_day,first_notice_with_parsed_ratio=min(
                                 d['published'] for d in documents if ratio in d['stated_ratios']),
                             result_sha256=result['sha256'],document_refs=[
                                 dict(sha256=d['sha256'],url=d['url'],published=d['published'])
                                 for d in documents]))
    write(out/'events.json',dict(parent_source_sha256=source,notice_manifests=inputs,events=rows,
                                 no_matched_notice=[k for k,docs in terms.items() if not docs]))
    files={p.name:artifact_file_identity(p) for p in out.iterdir() if p.name!='artifact_bundle.json'}
    ref=store.freeze_tree(out,expected_files=files)
    dest=root/'readback-split-rights'
    if not dest.exists():
        store.restore_tree(ref['sha256'],dest)
    if any(artifact_file_identity(dest/k)!=v for k,v in files.items()):
        raise ValueError('entitlement readback differs')
    print(len(rows),ref['sha256'],flush=True)


if __name__ == '__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root',type=Path)
    parser.add_argument('source')
    args=parser.parse_args()
    freeze(args.root,args.source)
