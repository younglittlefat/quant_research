"""Read all complete source118 originals, render first six pages plus imprint."""
from pathlib import Path
import hashlib
import json
import subprocess
import pypdf
import pdfplumber

ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'artifacts/aer-influenza-originals-v1'
POPPLER=Path('C:/Users/zijunliu/.cache/codex-runtimes/codex-primary-runtime/dependencies/native/poppler/Library/bin/pdftoppm.exe')


def main():
    assert not (OUT/'pdf-read.json').exists();capture=json.loads((OUT/'capture.json').read_text(encoding='utf-8'));results=[]
    for row in capture['sources']:
        if row['status']!='received':continue
        path=OUT/row['file'];assert hashlib.sha256(path.read_bytes()).hexdigest()==row['sha256'];name=path.parent.name
        result={'url':row['url'],'source_sha256':row['sha256'],'parent':row['parent']}
        try:
            pdf=pypdf.PdfReader(path);pages=[p.extract_text() or '' for p in pdf.pages]
            with pdfplumber.open(path) as other:alt=[p.extract_text() or '' for p in other.pages]
            assert len(pages)==len(alt)>0;target=OUT/'text'/name;target.mkdir(parents=True)
            (target/'pypdf.txt').write_text('\n\f\n'.join(pages),encoding='utf-8')
            (target/'pdfminer.txt').write_text('\n\f\n'.join(alt),encoding='utf-8')
            selected=sorted(set(list(range(min(6,len(pages))))+[len(pages)-1]));images=[]
            for i in selected:
                dest=OUT/'pages'/f'{name}-{i+1:02}';dest.parent.mkdir(exist_ok=True)
                p=subprocess.run([str(POPPLER),'-f',str(i+1),'-l',str(i+1),'-scale-to','1500','-png','-singlefile',str(path),str(dest)],capture_output=True)
                assert p.returncode==0 and dest.with_suffix('.png').exists()
                images.append({'page':i+1,'file':dest.with_suffix('.png').relative_to(OUT).as_posix()})
            result.update(status='read',pages=len(pages),metadata={str(k):str(v) for k,v in (pdf.metadata or {}).items()},
                pypdf_text_file=(target/'pypdf.txt').relative_to(OUT).as_posix(),pdfminer_text_file=(target/'pdfminer.txt').relative_to(OUT).as_posix(),
                rendered_pages=images,first_page=pages[0])
        except Exception as exc:result.update(status='unread',error_type=type(exc).__name__,error=str(exc)[:500])
        results.append(result)
    (OUT/'pdf-read.json').write_text(json.dumps({'PDFs':results,'engines':{'pypdf':pypdf.__version__,'pdfplumber':pdfplumber.__version__},'candidate_designed':False},ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps({'pdfs':len(results),'read':sum(r['status']=='read' for r in results),'pages':sum(r.get('pages',0) for r in results),'rendered':sum(len(r.get('rendered_pages',[])) for r in results)}))


if __name__=='__main__':main()
