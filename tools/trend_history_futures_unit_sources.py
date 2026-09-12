"""Capture primary exchange trading-unit evidence without market replay."""
from datetime import datetime,timezone
from pathlib import Path
import argparse
import json
import re

from pypdf import PdfReader
import requests

from trend_early_definitions import file_ref

SOURCES=[
    ('shfe-2018.pdf','https://www.shfe.com.cn/upload/20180502/1525244776532.pdf'),
    ('shfe-current.html','https://www.shfe.com.cn/reports/tradedata/dailyandweeklydata/?query_date=20260909&query_options=1&query_params=kx&query_product_code=zn_f'),
    ('dce-2013.pdf','https://www.dce.com.cn/dalianshangpin/resource/cms/2016/11/%E7%84%A6%E7%85%A4%E6%9C%9F%E8%B4%A7%E5%90%88%E7%BA%A6%E5%88%B6%E5%BA%A6%E8%AE%BE%E8%AE%A1%E8%AF%B4%E6%98%8E.pdf'),
    ('dce-2026.pdf','https://www.dce.com.cn/dce/file/2026-01-15/17684624156122c9a882b9ae6dcbb289019bc092f6fc1681.pdf'),
]
SUPPLEMENTAL=[
    ('shfe-current-memo.js','https://www.shfe.com.cn/images/reportMemo.js'),
    ('dce-2013-broker-copy.pdf','https://www.citicf.com/e-futures/attached/201706/14/cbd23c63-7f95-4bda-951e-29cb2e0f0220.pdf'),
    ('dce-2022-broker-copy.pdf','https://www.dzqh.com.cn/UploadFileDir/content_file/20220415153704099579727.pdf'),
    ('dce-2025-annex-copy.pdf','https://np-newsimg.dfcfw.com/download/A2_cms_f_20251219165022060337?abc3505.pdf=&direct=1'),
]
BLACK_METALS=[
    ('dce-j-2011-contract-copy.html','https://www.glqh.com/jt/37265.jhtml'),
    ('dce-j-2025-contract-copy.pdf','https://np-newsimg.dfcfw.com/download/A2_cms_f_20250327160736441518?abc7234.pdf=&direct=1'),
    ('dce-i-2020-contract-copy.html','https://www.bocifco.com/newsinfo.aspx?cid=4&id=42076'),
    ('dce-i-2024-contract-copy.pdf','https://www.htfc.com/wz_upload/png_upload/20240207/17072856162152a5658.pdf'),
]


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--out',required=True)
    group=parser.add_mutually_exclusive_group();group.add_argument('--supplemental',action='store_true')
    group.add_argument('--association-copy',action='store_true');group.add_argument('--black-metals',action='store_true');args=parser.parse_args()
    root=Path(args.out);assert not root.exists();root.mkdir(parents=True);receipts=[]
    sources=SUPPLEMENTAL if args.supplemental else SOURCES
    if args.association_copy:sources=[('dce-2018-association-copy.pdf','https://www.szfachina.org/media/upload/aaa/%E7%84%A6%E7%85%A4%E6%9C%9F%E8%B4%A7.pdf')]
    if args.black_metals:sources=BLACK_METALS
    for name,url in sources:
        receipt=dict(name=name,url=url,requested_at=datetime.now(timezone.utc).isoformat())
        try:
            response=requests.get(url,timeout=25);receipt['http_status']=response.status_code
            path=root/name;path.write_bytes(response.content);receipt['raw_ref']=file_ref(path)
            response.raise_for_status()
            if name.endswith('.pdf'):
                assert response.content.startswith(b'%PDF'),'response is not PDF'
                pages=[p.extract_text() or '' for p in PdfReader(path).pages]
            else:pages=[re.sub('<[^>]+>',' ',response.content.decode('utf-8'))]
            text_path=root/(name+'.txt');text_path.write_text('\n\f\n'.join(pages),encoding='utf-8')
            receipt['text_ref']=file_ref(text_path);receipt['pages']=len(pages)
            evidence=[]
            for number,page in enumerate(pages,1):
                compact=re.sub(r'\s+','',page)
                for match in re.finditer('交易单位|合约单位|60吨',compact):
                    evidence.append(dict(page=number,text=compact[max(0,match.start()-20):match.start()+350]))
            receipt['unit_evidence']=evidence;receipt['status']='captured' if evidence else 'no_unit_text_found'
        except Exception as exc:receipt.update(status='capture_failed',error_type=type(exc).__name__,error=str(exc)[:500])
        receipts.append(receipt);print(name,receipt['status'],flush=True)
        (root/'capture.json').write_text(json.dumps(dict(schema='trend_futures_unit_primary_capture.v1',sources=receipts,
            code_ref=file_ref(__file__),public_source_requests=len(receipts),provider_api_calls=0,candidate_returns_computed=0),
            ensure_ascii=False,sort_keys=True,indent=2)+'\n',encoding='utf-8')


if __name__=='__main__':main()
