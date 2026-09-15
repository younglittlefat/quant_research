"""Bounded worker for real PDF metadata and independent page-text extraction."""
from pathlib import Path
import argparse
import hashlib
import json
import platform
import sys
import pypdf
import pdfplumber


def read(path,destination):
    destination.mkdir(parents=True,exist_ok=True);result={'source_sha256':hashlib.sha256(path.read_bytes()).hexdigest(),
        'engines':{'python':sys.version,'pypdf':pypdf.__version__,'pdfplumber':pdfplumber.__version__},'page_errors':[]}
    try:
        reader=pypdf.PdfReader(path);result['pages']=len(reader.pages);result['metadata']={str(k):str(v) for k,v in (reader.metadata or {}).items()}
        for name in ['creation_date','modification_date']:
            try:
                value=getattr(reader.metadata,name,None);result[name]=value.isoformat() if value is not None else None
            except Exception as exc:result[name+'_error']={'type':type(exc).__name__,'message':str(exc)}
        pages=[];alt=[]
        for i,page in enumerate(reader.pages):
            try:pages.append(page.extract_text() or '')
            except Exception as exc:pages.append('');result['page_errors'].append({'engine':'pypdf','page':i+1,'error':str(exc)})
        with pdfplumber.open(path) as second:
            result['pdfplumber_pages']=len(second.pages)
            for i,page in enumerate(second.pages):
                try:alt.append(page.extract_text() or '')
                except Exception as exc:alt.append('');result['page_errors'].append({'engine':'pdfplumber','page':i+1,'error':str(exc)})
        assert len(pages)==len(alt)>0
        (destination/'pypdf.txt').write_text('\n\f\n'.join(pages),encoding='utf-8')
        (destination/'pdfminer.txt').write_text('\n\f\n'.join(alt),encoding='utf-8')
        result.update(status='read' if not result['page_errors'] else 'text_partial',
            pypdf_page_characters=[len(x) for x in pages],pdfminer_page_characters=[len(x) for x in alt],
            first_page=pages[0],last_page=pages[-1],text_files=['pypdf.txt','pdfminer.txt'])
    except Exception as exc:result.update(status='unread',error_type=type(exc).__name__,error=str(exc))
    (destination/'result.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('file');p.add_argument('destination');a=p.parse_args();read(Path(a.file),Path(a.destination))
