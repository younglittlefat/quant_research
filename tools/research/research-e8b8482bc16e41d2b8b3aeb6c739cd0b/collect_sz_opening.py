"""Collect Shenzhen ETF trading suspension notices for the frozen exchange universe."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import time
from zipfile import ZipFile

import requests

from quant_research.adapters.central import CentralStore
from quant_research.adapters.etf_source_capture import directory


def capture(path, method, url, **kwargs):
    if path.exists():
        return path.read_bytes()
    for attempt in range(4):
        try:
            response = requests.request(method, url, timeout=30, **kwargs)
            response.raise_for_status()
            raw = response.content
            if method == 'POST':
                if not isinstance(response.json().get('totalAnnouncement'), int):
                    raise ValueError('invalid disclosure index')
            elif not raw.startswith(b'%PDF-'):
                raise ValueError('invalid announcement PDF')
            path.write_bytes(raw)
            return raw
        except (ValueError, requests.RequestException):
            if attempt == 3:
                raise
            time.sleep(2 ** attempt)


def fetch(output):
    output.mkdir(parents=True, exist_ok=True)
    store = CentralStore()
    protocol = json.loads(store.resolve('8c90f0233221a5f7e1d466ebe93a9fd624577b16ede4e917857125436199a7a2').read_bytes())
    with ZipFile(store.resolve(protocol['source_sha256'])) as packet:
        codes = {row['ts_code'].split('.')[0] for row in directory(BytesIO(packet.read('raw/master.zip')))
                 if row['ts_code'].endswith('.SZ')}
    def listing(scope):
        year, term = scope
        rows = {}
        page = 1
        while True:
            end = min(f'{year}-12-31', '2026-12-07')
            params = dict(pageNum=page, pageSize=30, column='fund', tabName='fulltext',
                          searchkey=term, seDate=f'{year}-01-01~{end}', isHLtitle='false')
            raw = capture(output / f'{year}-{term}-{page:04}.json', 'POST',
                          'https://www.cninfo.com.cn/new/hisAnnouncement/query', data=params)
            data = json.loads(raw)
            for row in data['announcements'] or []:
                title = row['announcementTitle']
                if row['secCode'] in codes and '估值' not in title:
                    rows[row['adjunctUrl']] = (row['secCode'], title)
            if not data['hasMore']:
                return rows
            page += 1
    with ThreadPoolExecutor(max_workers=4) as pool:
        notices = {}
        for batch in pool.map(listing, [(y, term) for y in range(2014, 2027) for term in ('停牌', '复牌')]):
            notices.update(batch)
        def document(entry):
            path, (code, title) = entry
            url = 'https://static.cninfo.com.cn/' + path
            filename = Path(path).name
            raw = capture(output / filename, 'GET', url)
            return dict(symbol=code+'.SZ', title=title, published=path.split('/')[1], url=url,
                        file=filename, sha256=sha256(raw).hexdigest())
        result = list(pool.map(document, sorted(notices.items())))
    (output / 'index.json').write_text(json.dumps(result, ensure_ascii=False), encoding='utf8')
    print('documents', len(result), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output', type=Path)
    fetch(parser.parse_args().output)
