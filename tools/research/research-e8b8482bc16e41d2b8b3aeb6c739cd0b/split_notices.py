"""Collect issuer notices around unexplained factor changes, without inferring entitlements."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from hashlib import sha256
import json
from pathlib import Path
import re

import requests


def announcements(symbol, start, end):
    code, exchange = symbol.split('.')
    rows = {}
    if exchange == 'SH':
        params = {'sqlId':'COMMON_PL_JJXX_JJGG_NEW_L', 'isPagination':'true',
                  'type':'inParams', 'SECURITY_CODE':code, 'START_DATE':start,
                  'END_DATE':end, 'DATE_DESC':1, 'pageHelp.pageSize':100,
                  'pageHelp.beginPage':1, 'pageHelp.cacheSize':1}
        for page in range(1,100):
            params.update({'pageHelp.pageNo':page, 'pageHelp.endPage':page, 'pageHelp.beginPage':page})
            response = requests.get('https://query.sse.com.cn/commonQuery.do',params=params,
                                    headers={'Referer':'https://www.sse.com.cn/'},timeout=25)
            response.raise_for_status()
            data = response.json()
            for row in data['result']:
                if row['SECURITY_CODE'] == code and re.search('折算|拆分|合并',row['TITLE']):
                    rows['https://www.sse.com.cn'+row['URL']] = (row['TITLE'],row['SSEDATE'])
            if page >= data['pageHelp']['pageCount']:
                break
    else:
        for term in ('份额折算','份额拆分','份额合并'):
            for page in range(1,100):
                response = requests.post('https://www.cninfo.com.cn/new/hisAnnouncement/query',
                    data=dict(pageNum=page,pageSize=30,column='fund',tabName='fulltext',
                              searchkey=term,seDate=f'{start}~{end}',isHLtitle='false'),timeout=25)
                response.raise_for_status()
                data = response.json()
                for row in data['announcements'] or []:
                    if row['secCode'] == code:
                        rows['https://static.cninfo.com.cn/'+row['adjunctUrl']] = (
                            row['announcementTitle'],row['adjunctUrl'].split('/')[1])
                if not data['hasMore']:
                    break
    return rows


def collect(root, key):
    symbol, day = key
    target = root / (symbol+'-'+day)
    target.mkdir(exist_ok=True)
    index = target/'notices.json'
    if index.exists():
        return
    event = date.fromisoformat(f'{day[:4]}-{day[4:6]}-{day[6:]}')
    notices = announcements(symbol,(event-timedelta(days=35)).isoformat(),(event+timedelta(days=9)).isoformat())
    found = []
    for url,(title,stamp) in sorted(notices.items()):
        response = requests.get(url,timeout=30)
        response.raise_for_status()
        raw = response.content
        if not raw.startswith(b'%PDF-'):
            raise ValueError('non-PDF issuer notice '+url)
        digest = sha256(raw).hexdigest()
        (target/(digest+'.pdf')).write_bytes(raw)
        found.append(dict(title=title,published=stamp,url=url,sha256=digest,bytes=len(raw)))
    index.write_text(json.dumps(found,ensure_ascii=False),encoding='utf8')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('changes',type=Path)
    parser.add_argument('out',type=Path)
    args = parser.parse_args()
    args.out.mkdir(parents=True,exist_ok=True)
    changes = json.loads(args.changes.read_bytes())
    keys = [(s,r['day']) for s,rows in changes.items() for r in rows if not r['cash_ex']]
    with ThreadPoolExecutor(max_workers=4) as pool:
        jobs = [(k,pool.submit(collect,args.out,k)) for k in keys]
        failures = []
        for k,job in jobs:
            try:
                job.result()
            except (ValueError, requests.RequestException, KeyError, TypeError) as exc:
                failures.append([k,str(exc)])
    print('checked',len(keys),'errors',len(failures),failures[:5],flush=True)
    (args.out/'errors.json').write_text(json.dumps(failures),encoding='utf8')
