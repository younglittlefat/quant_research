"""Cross-check the factor-driven investigation against exchange-wide result notices."""
from concurrent.futures import ThreadPoolExecutor
import argparse
import json
from pathlib import Path
from zipfile import ZipFile

import requests

from quant_research.adapters.central import CentralStore


def query(year, word, exchange):
    start = f'{year}-01-01'
    end = min(f'{year}-12-31','2026-12-07')
    found = []
    for page in range(1,1000):
        if exchange == 'SH':
            resp = requests.get('https://query.sse.com.cn/commonQuery.do',
                params={'type':'inParams','sqlId':'COMMON_PL_JJXX_JJGG_NEW_L','isPagination':'true',
                        'TITLE':word,'START_DATE':start,'END_DATE':end,'DATE_DESC':1,
                        'pageHelp.pageSize':100,'pageHelp.pageNo':page,'pageHelp.beginPage':page,
                        'pageHelp.endPage':page,'pageHelp.cacheSize':1},
                headers={'Referer':'https://www.sse.com.cn/'},timeout=25)
            resp.raise_for_status()
            body = resp.json()
            for row in body['result']:
                found.append((row['SECURITY_CODE']+'.SH',row['SSEDATE'],row['TITLE'],
                              'https://www.sse.com.cn'+row['URL']))
            if page>=body['pageHelp']['pageCount']:
                break
        else:
            resp = requests.post('https://www.cninfo.com.cn/new/hisAnnouncement/query',
                data=dict(pageNum=page,pageSize=30,column='fund',tabName='fulltext',
                          searchkey=word,seDate=f'{start}~{end}',isHLtitle='false'),timeout=25)
            resp.raise_for_status()
            body = resp.json()
            for row in body['announcements'] or []:
                found.append((row['secCode']+'.SZ',row['adjunctUrl'].split('/')[1],
                              row['announcementTitle'],'https://static.cninfo.com.cn/'+row['adjunctUrl']))
            if not body['hasMore']:
                break
    return found


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source')
    parser.add_argument('out',type=Path)
    args = parser.parse_args()
    with ZipFile(CentralStore().resolve(args.source)) as packet:
        codes = {r['ts_code'] for r in json.loads(packet.read('directory.json'))}
    work = [(year,word,venue) for year in range(2014,2027) for venue in ('SH','SZ')
            for word in ('折算结果','拆分结果','合并结果')]
    with ThreadPoolExecutor(max_workers=4) as pool:
        jobs = [pool.submit(query,*key) for key in work]
        inventory = {r for job in jobs for r in job.result() if r[0] in codes}
    args.out.write_text(json.dumps(sorted(inventory),ensure_ascii=False),encoding='utf8')
