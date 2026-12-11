from pathlib import Path
import ast
p=Path(__file__).with_name('company_action_note.py');text=p.read_text(encoding='utf-8')
text=text.replace('from pypdf import PdfReader',"import sys\nPDF_RUNTIME=Path('C:/Users/zijunliu/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/Lib/site-packages')\nsys.path.append(str(PDF_RUNTIME))\nimport pypdf\nassert Path(pypdf.__file__).resolve().is_relative_to(PDF_RUNTIME.resolve())\nfrom pypdf import PdfReader")
text=text.replace("'scope':'Read-only attribution;", "'pdf_reader':{'module':pypdf.__file__,'runtime':'Explicit bundled pure-Python PDF dependency; researchinterpreter/PYTHONPATH unchanged'},'scope':'Read-only attribution;")
q=p.with_name('company_action_note_v2.py');assert not q.exists();ast.parse(text);q.write_text(text,encoding='utf-8');print('PDFreader only fixed viaexplicit appbundled dependency; originalfailure/code retained',flush=True)
