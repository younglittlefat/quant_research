"""Supplemental rendering and explicitly reviewed source123 transcription."""
from copy import deepcopy
from pathlib import Path
import argparse,json,re,shutil,subprocess
from aer_influenza_final_gaps import ROOT,OUT,SOURCE122,ref
from aer_influenza_large_originals import POPPLER
from quant_research.adapters.storage import read_json,write_json,file_hash


def render():
    dest=OUT/'images';dest.mkdir(exist_ok=False);receipts=[]
    for page in [1,3,4,24]:
        prefix=dest/f'2023-W48-p{page:02}'
        args=[str(POPPLER),'-f',str(page),'-l',str(page),'-singlefile','-scale-to','1700','-png',str(OUT/'raw/000/response.body'),str(prefix)]
        p=subprocess.run(args,capture_output=True,timeout=60)
        (dest/f'p{page:02}-stderr.txt').write_bytes(p.stderr)
        assert p.returncode==0 and prefix.with_suffix('.png').is_file()
        receipts.append({'page':page,'file':prefix.with_suffix('.png').relative_to(OUT).as_posix(),'sha256':file_hash(prefix.with_suffix('.png')),'returncode':p.returncode,'command':args})
    write_json(OUT/'render-receipts.json',{'images':receipts,'poppler_ref':ref(POPPLER),'inspector_ref':ref(__file__)})
    print(json.dumps({'rendered':len(receipts)}))


def finalize():
    # Run only after the primary agent has viewed all four rendered pages.
    images=read_json(OUT/'render-receipts.json')['images']
    labels=['tested','positive','A','H3','H1','A_unsubtyped','B','B_untyped','Victoria','Yamagata']
    values=[[5726,6306,12032],[2900,2601,5501],[2518,2339,4857],[2513,2294,4807],[5,45,50],[0,0,0],[382,262,644],[3,1,4],[379,261,640],[0,0,0]]
    percents=[None,['50.6','41.2','45.7'],['86.8','89.9','88.3'],['99.8','98.1','99.0'],['0.2','1.9','1.0'],None,['13.2','10.1','11.7'],['0.8','0.4','0.6'],['99.2','99.6','99.4'],None]
    checks=[]
    for name,row in zip(labels,values):checks.append({'check':name+'_regional_sum','pass':row[0]+row[1]==row[2]})
    for col in range(3):
        for name,parent,children in [('positive',1,[2,6]),('A',2,[3,4,5]),('B',6,[7,8,9])]:
            checks.append({'check':f'{name}_subtypes_{col}','pass':values[parent][col]==sum(values[i][col] for i in children)})
    for idx,den in [(1,0),(2,1),(3,2),(4,2),(6,1),(7,6),(8,6)]:
        for col in range(3):
            printed=percents[idx][col];calculated=100*values[idx][col]/values[den][col]
            checks.append({'check':f'{labels[idx]}_percent_{col}','printed':printed,'calculated':calculated,'pass':abs(calculated-float(printed))<=0.05000001})
    text_matches=[]
    for engine in ['pypdf','pdfminer']:
        page=(OUT/f'text/000/{engine}.txt').read_text(encoding='utf-8').split('\n\f\n')[3]
        compact=re.sub(r'\s+','',page)
        for name,row,percent in zip(labels,values,percents):
            expected=''.join(str(v)+(f'({percent[i]}%)' if percent else '') for i,v in enumerate(row))
            text_matches.append({'engine':engine,'row':name,'pass':expected in compact})
    assert all(c['pass'] for c in checks+text_matches)
    sample={'period':'2023-W48','images_actually_viewed':images,'visible_issue':781,'visible_week_dates':['2023-11-27','2023-12-03'],
        'visible_imprint_date':'2023-12-07','labels':labels,'counts':values,'printed_percentages':percents,'ILI_percent_south_north':[8.6,7.4],
        'previous_ILI_percent_south_north':[8.0,7.1],'numeric_cells':30,'relations':checks,'text_matches':text_matches,
        'boundary':'Only this main laboratory table and these four pages were visually reviewed; other sections were extracted but not fully validated.'}
    write_json(OUT/'sample-review.json',sample)
    inventory=deepcopy(read_json(SOURCE122/'attachment-inventory.json'));entry=next(r for r in inventory['records'] if r['period']=='2023-W48')
    source=read_json(OUT/'capture.json')['sources'][0];result=read_json(OUT/'pdf-read.json')['PDFs'][0]['result']
    assert entry['complete_original'] is None and result['status']=='read' and result['pages']==24 and not result['page_errors']
    entry['complete_original']={'source_root':str(OUT),'file':source['file'],'sha256':source['sha256'],'bytes':source['bytes'],'pages':24,'read_status':'read'}
    w50=next(r for r in inventory['records'] if r['period']=='2021-W50')
    w50['source123_route_failures']=[{k:r.get(k) for k in ['url','returncode','http_status','curl_error','bytes','sha256']} for r in read_json(OUT/'capture.json')['sources'][1:]]
    assert len(inventory['records'])==265 and sum(r['complete_original'] is not None for r in inventory['records'])==264
    write_json(OUT/'attachment-inventory.json',inventory)
    plan=read_json(OUT/'plan.json')
    review={'status':'blocked_qualification','source_ready_for_development':False,'candidate_designed':False,
        'observed':'Recovered the exact 9,044,284-byte 2023W48 original: both engines read 24 pages, four rendered pages viewed, 30 main-table count cells and 40 arithmetic relations checked. Coverage is 264/265 originals. Both legacy-domain notices failed DNS resolution (curl6, HTTP0); no page or new attachment was obtained.',
        'explanation':'The documented 2023W48 TLS gap is resolved. The advertised legacy-host route hypothesis did not resolve 2021W50. Original availability is separate from complete field validation, first-vintage public timing and strategy qualification.',
        'memory_application':plan['memory_application'],
        'failure_boundary':'Preserve source121 size-limit and source122 TLS failures, the original 2021W50 HTTP404 and unchanged current notice, both new DNS failures, all previous content/version conflicts and unknown clocks. These are source-route outcomes, not economic negative results. No interpolation or adjacent-week substitution.',
        'next_action':'Continue source qualification using newly observed authoritative routes or validate fields in the 264 available originals; retain the 2021W50 gap and require new evidence before retrying unchanged failed routes. Freeze an economic formula only after the required real inputs are ready.',
        'reopen_condition':'New observed authoritative attachment/routing evidence for 2021W50, or an explicitly bounded field/version validation contract. Unchanged DNS/404 routes alone do not justify another identical retry.',
        'metrics':{'periods':265,'complete_originals':264,'remaining_periods':['2021-W50'],'new_originals':1,'new_pages_read':24,'pages_visually_checked':4,'numeric_cells':30,'arithmetic_relations':len(checks),'failed_relations':0,'legacy_DNS_failures':2,'calls':3},
        'metadata':result['metadata'],'creation_date':result['creation_date'],'modification_date':result['modification_date'],
        'version_boundary':'Cover and imprint require rendering because both text engines returned zero characters on pages1 and24. Raw CreationDate has unusual +01:43 offset and is retained. Imprint2023-12-07, HTTP Last-Modified2023-12-08, and current download do not establish original public availability.',
        'new_accounts':0,'full_candidate_return':None,'deployment_allowed':False}
    write_json(OUT/'review.json',review)
    write_json(OUT/'execution-completion.json',{'capture_session':69651,'capture_exitcode':0,'reader_action':'read','reader_exitcode':0,'streaming_companion_used':False,'render_children_waited':True,'owned_helpers_running':False,'images_actually_viewed':4,'temporary_test_directories_created':False})
    shutil.copyfile(__file__,OUT/Path(__file__).name)
    print(json.dumps(review['metrics']))


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('action',choices=['render','finalize']);{'render':render,'finalize':finalize}[p.parse_args().action]()
