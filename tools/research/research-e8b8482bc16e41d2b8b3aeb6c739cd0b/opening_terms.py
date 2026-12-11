"""Extract the explicitly timed secondary-market halts from SSE and issuer disclosures."""
import argparse
from datetime import date
import json
from pathlib import Path
import re
import unicodedata

import fitz
import pandas as pd


STAMP = re.compile(r'(\d{4})年(\d{1,2})月(\d{1,2})日')


def sz_terms(notice, text):
    """Separate a definite morning instruction from possible later trading halts."""
    events = []
    for sentence in re.split(r'[。；;！]', text):
        for match in STAMP.finditer(sentence):
            tail = sentence[match.end():]
            tail = re.sub(r'^\((?:星期|周)[一二三四五六日天]\)', '', tail)
            tail = tail.lstrip(')')
            day = date(*map(int, match.groups())).isoformat()
            if re.match(r'(?:当天|当日|当日上午|上午|当日上午的)?(?:开市|开盘)?(?:起)?(?:恢复交易|复牌)', tail):
                state = 'resume_open'
            elif re.match(r'13:00起(?:开始)?停牌', tail):
                state = 'afternoon_halt'
            elif re.match(r'(?:当日|当天|于|上午|当日上午)?10[:点]30(?:分)?(?:起)?(?:复牌|恢复交易)', tail):
                state = 'halt_open'
            elif re.match(r'(?:当天|当日|上午|当日上午|的上午)?(?:开市|开盘|9:15|9:30)(?:起)?[^,，。]{0,65}?停牌', tail):
                state = 'halt_open'
            elif re.match(r'(?:当日|当天)?(?:开始|起|起开始|当日起|当天开始)?(?:持续|连续|临时)?停牌', tail):
                state = 'halt_open'
            else:
                continue
            events.append(dict(symbol=notice['symbol'], day=day, state=state,
                               clause=sentence[max(0, match.start()-24):match.end()+95],
                               notice_sha256=notice['sha256'], url=notice['url']))
    return events


def extract(root):
    folder = root/'phase2b-sz-notices'
    notices = json.loads((folder/'index.json').read_bytes())
    found, unresolved = [], []
    for notice in notices:
        with fitz.open(folder/notice['file']) as doc:
            text = unicodedata.normalize('NFKC', ''.join(''.join(p.get_text().split()) for p in doc))
        terms = sz_terms(notice, text)
        if not terms and '停牌股票公允价值' not in notice['title']:
            unresolved.append(notice)
        found.extend(terms)
    (root/'phase2b-sz-opening-terms.json').write_text(json.dumps(found, ensure_ascii=False), encoding='utf8')
    (root/'phase2b-sz-unresolved.json').write_text(json.dumps(unresolved, ensure_ascii=False), encoding='utf8')
    if unresolved:
        raise ValueError(f'{len(unresolved)} unresolved Shenzhen notices')
    # The execution input records an opening refusal even when continuous
    # trading later produced a valid daily close.
    sessions = pd.read_parquet(root/'close.parquet', columns=[]).index
    halt = {}
    for term in found:
        if term['state'] == 'halt_open':
            halt[term['symbol'], term['day']] = 'morning'
    for path in sorted((root/'phase2b-opening-sources').glob('sse-*.json')):
        for row in json.loads(path.read_bytes())['result']:
            clock = row['stopTime'].strip()
            if clock == '13':
                continue
            start = pd.Timestamp(row['startStopDate'])
            end = pd.Timestamp(row['endStopDate']) if row['endStopDate'] else sessions[-1]
            for day in sessions[(sessions >= start) & (sessions <= end)]:
                if clock in ('9', '9h', '915'):
                    value = 'morning'
                elif clock in ('WH', ''):
                    value = 'full'
                else:
                    raise ValueError(f'unknown SSE halt time {clock}')
                halt[row['secCode']+'.SH', str(day.date())] = value
    out = root/'phase2b-execution-terms'
    out.mkdir(exist_ok=True)
    (out/'opening.json').write_text(json.dumps([[s,d,v] for (s,d),v in sorted(halt.items())],
                                                separators=(',', ':')), encoding='utf8')
    print(len(found), len(unresolved), flush=True)


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('root', type=Path)
    extract(cli.parse_args().root)
