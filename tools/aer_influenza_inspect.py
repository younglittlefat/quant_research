"""Read only actual source116 PDFs using bundled independent PDF libraries."""
from pathlib import Path
import hashlib
import json
import re
import subprocess

from pypdf import PdfReader
import pdfplumber

ROOT=Path(__file__).resolve().parents[1]; OUT=ROOT/'artifacts/aer-influenza-source-v1'
POPPLER=Path('C:/Users/zijunliu/.cache/codex-runtimes/codex-primary-runtime/dependencies/native/poppler/Library/bin/pdftoppm.exe')


def main():
    assert not (OUT/'pdf-read.json').exists(); capture=json.loads((OUT/'capture.json').read_text(encoding='utf-8'))
    results=[]
    for row in capture['sources']:
        if row.get('format')!='pdf' or row['status']!='received': continue
        path=OUT/row['file']; assert hashlib.sha256(path.read_bytes()).hexdigest()==row['sha256']
        reader=PdfReader(path); pages=[p.extract_text() or '' for p in reader.pages]
        with pdfplumber.open(path) as pdf: other=[p.extract_text() or '' for p in pdf.pages]
        name=path.parent.name; target=OUT/'text'/name; target.mkdir(parents=True)
        (target/'pypdf.txt').write_text('\n\f\n'.join(pages),encoding='utf-8')
        (target/'pdfminer.txt').write_text('\n\f\n'.join(other),encoding='utf-8')
        selected=[0]
        for i,text in enumerate(pages):
            if '流感样病例' in text and ('%' in text or '％' in text) and i not in selected:
                selected.append(i); break
        for i,text in enumerate(pages):
            if '阳性' in text and ('表1' in text.replace(' ','') or '表 1' in text) and i not in selected:
                selected.append(i); break
        images=[]
        for i in selected:
            dest=OUT/'pages'/f'{name}-{i+1:02}'; dest.parent.mkdir(exist_ok=True)
            r=subprocess.run([str(POPPLER),'-f',str(i+1),'-l',str(i+1),'-scale-to','1500','-png','-singlefile',str(path),str(dest)],capture_output=True)
            assert r.returncode==0 and dest.with_suffix('.png').exists()
            images.append({'page':i+1,'file':dest.with_suffix('.png').relative_to(OUT).as_posix()})
        results.append({'url':row['url'],'source_sha256':row['sha256'],'parent':row['parent'],'pages':len(pages),
            'metadata':{str(k):str(v) for k,v in (reader.metadata or {}).items()},'pypdf_text_file':(target/'pypdf.txt').relative_to(OUT).as_posix(),
            'pdfminer_text_file':(target/'pdfminer.txt').relative_to(OUT).as_posix(),'rendered_pages':images,
            'first_page':pages[0],'keyword_paragraphs':[{'page':i+1,'text':t} for i,t in enumerate(pages) if any(w in t for w in ['流感样病例','阳性','哨点'])]})
    (OUT/'pdf-read.json').write_text(json.dumps({'PDFs':results,'candidate_formula_or_returns':False},ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps({'pdfs':len(results),'pages':sum(r['pages'] for r in results),'rendered':sum(len(r['rendered_pages']) for r in results)},ensure_ascii=False))


if __name__=='__main__': main()
