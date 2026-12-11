"""Index statements of split terms in the collected issuer documents for reconciliation."""
import argparse
from datetime import date
from decimal import Decimal
from hashlib import sha256
import json
from pathlib import Path
import re
import unicodedata

import fitz


def terms(text):
    number = r'(\d+(?:\.\d+)?)'
    # Only a statement of the number of new shares per old share is admissible.
    patterns = [rf'(?:按|按照|比例为)1:{number}(?![\d.])',
                rf'(?:拆分|合并|折算)比例(?:为|是|:)?{number}(?![\d.:])',
                rf'每1份基金份额(?:拆为|拆成|拆分为){number}份']
    ratios = {Decimal(v) for pat in patterns for v in re.findall(pat,text)}
    for old, new in re.findall(rf'每{number}份基金份额合并为{number}份',text):
        ratios.add(Decimal(new)/Decimal(old))
    for old in re.findall(rf'按{number}:1的合并比例',text):
        ratios.add(Decimal(1)/Decimal(old))
    for old in re.findall(rf'每{number}份(?:基金)?份额(?:变更|合并)为1份',text):
        ratios.add(Decimal(1)/Decimal(old))
    if '上进位' in text or '均进位为1份' in text:
        rounding = 'ceil'
    elif any(s in text for s in ('截位','小数部分舍去','不足1份部分归入基金资产')):
        rounding = 'floor'
    else:
        rounding = None
    stamp = r'(\d{4})年(\d{1,2})月(\d{1,2})日'
    def dates(patterns):
        return sorted({date(int(y),int(m),int(d)).isoformat() for pattern in patterns
                       for y,m,d in re.findall(pattern,text)})
    record = dates([r'权益登记日\((?:[^()。]{0,12}即)?'+stamp,
                    stamp+r'\((?:基金|份额|拆分|折算|合并)*权益登记日\)',
                    r'权益登记日(?:\(T日\))?[为:]'+stamp,
                    stamp+r'为(?:份额)?(?:拆分|折算|合并)?权益登记日'])
    if not record and '份额拆分日登记在册' in text:
        record = dates([r'份额拆分日:'+stamp])
    return sorted(str(v) for v in ratios), rounding, record, dates([stamp])


def read(folder):
    inventory = {}
    for path in sorted(folder.glob('*/notices.json')):
        documents = []
        for row in json.loads(path.read_bytes()):
            pdf = path.parent/(row['sha256']+'.pdf')
            raw = pdf.read_bytes()
            if sha256(raw).hexdigest()!=row['sha256']:
                raise ValueError('notice bytes differ')
            with fitz.open(stream=raw,filetype='pdf') as doc:
                text = unicodedata.normalize('NFKC',''.join(''.join(p.get_text().split()) for p in doc))
            ratios, rounding, record, dates = terms(text)
            documents.append(dict(**row,stated_ratios=ratios,rounding=rounding,record_dates=record,
                                  mentioned_dates=dates))
        inventory[path.parent.name] = documents
    return inventory


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder',type=Path)
    parser.add_argument('output',type=Path)
    args = parser.parse_args()
    args.output.write_text(json.dumps(read(args.folder),ensure_ascii=False),encoding='utf8')
