"""Extract dated links from captured public HTML; requires bundled lxml."""
from pathlib import Path
from urllib.parse import urljoin
import hashlib
import json
import re
import sys

from lxml import html

OUT = Path(__file__).resolve().parents[1]/'artifacts/aer-commodity-public-state-v1'


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')


def main():
    receipt = json.loads((OUT/'capture-receipt.json').read_text(encoding='utf-8'))
    requests = []; documents = []
    for r in receipt['sources']:
        if r['status'] != 'received' or not r['file'].endswith('.html'):
            continue
        path = OUT/r['file']; assert digest(path) == r['sha256']
        raw = path.read_text(encoding='utf-8'); doc = html.fromstring(raw)
        if '_list_' in r['file'] and sys.argv[1] == 'list':
            links = doc.xpath('//a[contains(@href,"/exchange/notice/detail/") or contains(@href,"/exchange/weight/detail/")]')
            for a in links:
                literal = a.get('href'); title = a.text_content().strip()
                parent_text = a.getparent().text_content().strip()
                dates = re.findall(r'20\d\d-\d\d-\d\d', parent_text)
                assert len(dates) == 1, (literal, parent_text)
                lower = '2021-03-01' if '/weight/' in literal else '2021-01-01'
                if not lower <= dates[0] <= '2026-07-16':
                    continue
                kind = 'weight' if '/weight/' in literal else 'notice'
                requests.append({'url': urljoin(r['url'], literal), 'literal_reference': literal,
                    'file': f'esunny_{kind}_{literal.rsplit("/",1)[1]}.html', 'title': title,
                    'listed_date': dates[0], 'parent_file': r['file'], 'parent_url': r['url'], 'parent_sha256': r['sha256']})
        elif sys.argv[1] == 'details' and re.fullmatch(r'esunny_(notice|weight)_\d+.html', r['file']):
            # Scripts/styles are excluded from the document text projection.
            for node in doc.xpath('//script|//style|//noscript'):
                node.drop_tree()
            heading = doc.xpath('//h1')
            assert heading, r['file']
            content = heading[0].getparent().getparent()
            documents.append({'file': r['file'], 'sha256': r['sha256'], 'url': r['url'],
                              'text': content.text_content().strip(),
                              'tables': [[[cell.text_content().strip() for cell in row.xpath('./td|./th')]
                                          for row in table.xpath('.//tr')] for table in content.xpath('.//table')]})
            for node in content.xpath('.//*[@href or @src]'):
                literal = node.get('href') or node.get('src')
                if '/profile/upload/' not in literal or not re.search(r'\.(pdf|png|jpg|jpeg)$', literal, re.I):
                    continue
                url = urljoin(r['url'], literal)
                if url in {x['url'] for x in requests}:
                    continue
                requests.append({'url': url, 'literal_reference': literal,
                    'file': 'attachment_'+hashlib.sha256(url.encode()).hexdigest()[:12]+Path(literal).suffix.lower(),
                    'parent_file': r['file'], 'parent_url': r['url'], 'parent_sha256': r['sha256']})
    write(OUT/f'followup-{sys.argv[1]}-requests.json', {'requests': requests})
    write(OUT/'followup-requests.json', {'requests': requests})
    if documents:
        write(OUT/'document-text.json', documents)
    print(json.dumps({'requests': len(requests), 'documents': len(documents),
        'by_kind': {k: sum(k in x['file'] for x in requests) for k in ['notice','weight','attachment']},
        'titles': [x.get('title',x['file']) for x in requests]}, ensure_ascii=True))


if __name__ == '__main__':
    main()
