"""Keep full raw identities, metadata and explicit projection corrections for source122."""
from collections import Counter
from copy import deepcopy
from pathlib import Path
import argparse,json,re,shutil,subprocess
from aer_influenza_large_originals import ROOT,OUT,PREP,SOURCE121,SAMPLES,POPPLER,notice_attachment,ref
from aer_influenza_period_originals_inspect import compact
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json,write_json,file_hash


def render():
    path=OUT/('pdf-read.json' if (OUT/'pdf-read.json').exists() else 'pdf-read-progress.json');rows=read_json(path)['PDFs']
    target=OUT/'rendered-pages.json';rendered=read_json(target)['pages'] if target.exists() else [];seen={(r['period'],r['page']) for r in rendered}
    for row in rows:
        if row['period'] not in SAMPLES or row['result']['status']!='read':continue
        for page in sorted({1,3,4,row['result']['pages']}):
            if (row['period'],page) in seen:continue
            dest=OUT/'pages'/f"{row['period']}-{page:02}";dest.parent.mkdir(exist_ok=True)
            p=subprocess.run([str(POPPLER),'-f',str(page),'-l',str(page),'-scale-to','1500','-png','-singlefile',str(OUT/row['source']['file']),str(dest)],capture_output=True,timeout=60)
            dest.with_suffix('.stdout.txt').write_bytes(p.stdout);dest.with_suffix('.stderr.txt').write_bytes(p.stderr);assert p.returncode==0
            rendered.append({'period':row['period'],'page':page,'file':dest.with_suffix('.png').relative_to(OUT).as_posix(),
                'sha256':file_hash(dest.with_suffix('.png')),'source_sha256':row['source']['sha256'],'returncode':p.returncode})
            write_json(target,{'pages':rendered,'visual_inspection_recorded_separately':True});seen.add((row['period'],page))
    print(json.dumps({'rendered_pages':len(rendered),'periods':sorted({r['period'] for r in rendered})}),flush=True)


def inspect():
    capture=read_json(OUT/'capture.json');reader=read_json(OUT/'pdf-read.json');pf=read_json(PREP/'preflight.json');assert capture['complete'] and reader['complete']
    s=CentralStore();source_manifest=read_json(s.resolve(pf['source121_ref']['sha256']))['files']
    old_inventory=read_json(s.resolve(source_manifest['attachment-inventory.json']['sha256']))['records'];assert old_inventory==read_json(SOURCE121/'attachment-inventory.json')['records']
    inventory=deepcopy(old_inventory);byperiod={r['period']:r for r in inventory};corrections=[]
    old_notices=read_json(s.resolve(source_manifest['notice-read.json']['sha256']))['records']
    for old in old_notices:
        row=byperiod[old['source']['period']];source=old['source'];obj=source_manifest[source['file']];raw=s.resolve(obj['sha256']).read_bytes()
        assert obj['sha256']==source['sha256']==row['notice_sha256']
        link,parsed=notice_attachment(source['url'],raw,row['period']);issue=pf['source119_issue_expectations'][row['period']]
        assert link==old['attachment'] and parsed==old['parsed'] and link['url']==row['PDF_URL'] and link['issue_numbers']==[issue]
        before={k:row.get(k) for k in ['notice_status','expected_issue']};row['prior_projection_notice_status']=row['notice_status'];row.update(notice_status='received',expected_issue=issue)
        corrections.append({'period':row['period'],'before':before,'after':{'notice_status':'received','expected_issue':issue},'actual_source121_notice_ref':obj,
            'issue_origin':'NAS source119 frozen265report order, consistent with all263 pre-existing issue fields and actual unique attachment anchor.'})
    notice=read_json(OUT/'notice-read.json');n=notice['source'];entry=byperiod[n['period']]
    if n['status']=='received':
        old_path=Path(n['prior_parent']['source_root'])/n['prior_parent']['file'];assert file_hash(old_path)==n['prior_parent']['sha256']
        same_bytes=(OUT/n['file']).read_bytes()==old_path.read_bytes();entry.update(notice_status='received',notice_source_root=str(OUT),notice_file=n['file'],notice_sha256=n['sha256'])
        if notice['attachment']:
            entry.update(PDF_URL=notice['attachment']['url'],PDF_anchor=notice['attachment']['text'])
    else:same_bytes=None
    pdfs=[r for r in capture['sources'] if r['kind']=='pdf'];successful=[r for r in pdfs if r['status']=='received'];failed=[r for r in pdfs if r['status']!='received'];records=[]
    assert {r['period'] for r in successful}=={r['period'] for r in reader['PDFs']}
    for row in reader['PDFs']:
        result=row['result'];source=row['source'];entry=byperiod[row['period']]
        assert entry['complete_original'] is None and file_hash(OUT/source['file'])==source['sha256']==result['source_sha256'] and result==read_json(OUT/row['result_file'])
        covers={};imprints={};overviews={};pages_by_engine={}
        for engine,key in [('pypdf','pypdf_page_characters'),('pdfminer','pdfminer_page_characters')]:
            path=(OUT/row['result_file']).parent/(engine+'.txt')
            if not path.exists():continue
            pages=re.split(r'\r?\n\f\r?\n',path.read_text(encoding='utf-8'));assert list(map(len,pages))==result[key] and len(pages)==result['pages'];pages_by_engine[engine]=pages
            front=compact(pages[0]);found=[f'{y}-W{int(w):02}' for y,w in re.findall(r'(20\d{2})年第(\d+)周',front)];issues=[int(x) for x in re.findall(r'总第(\d+)期',front)]
            covers[engine]={'characters':len(pages[0]),'periods':found,'issues':issues,'identity_matches':found==[row['period']] and issues==[pf['source119_issue_expectations'][row['period']]]}
            imprints[engine]=re.findall(r'编发日期[:：](20\d{2})年(\d{1,2})月(\d{1,2})日',compact(pages[-1]))
            overviews[engine]=re.findall(r'截至(20\d{2})年(\d{1,2})月(\d{1,2})日',compact(pages[2])) if len(pages)>2 else []
        records.append({'period':row['period'],'source_sha256':source['sha256'],'result_file':row['result_file'],'pages':result.get('pages'),'read_status':result['status'],
            'page_errors':result.get('page_errors',[]),'cover_text':covers,'imprint_parts':imprints,'overview_parts':overviews,'metadata':result.get('metadata',{}),
            'creation_date':result.get('creation_date'),'modification_date':result.get('modification_date'),
            'current_HTTP_last_modified':source.get('headers',{}).get('fields',{}).get('last-modified',[]),
            'old_declared_lengths':source.get('source121_failure',{}).get('declared_content_lengths',[]),'new_bytes':source['bytes'],
            'weekly_fields_qualified':False,'first_vintage_qualified':False,'manual_full_document_review':False})
        entry['complete_original']={'source_root':str(OUT),'file':source['file'],'sha256':source['sha256'],'bytes':source['bytes'],'read_status':result['status'],'pages':result.get('pages')}
    for row in failed:byperiod[row['period']]['source122_failure']={k:row.get(k) for k in ['url','returncode','http_status','curl_error','error_type','error','bytes','sha256']}
    missing=[r for r in inventory if r['complete_original'] is None]
    metrics={'network_calls':capture['calls'],'successful_notices':int(n['status']=='received'),'successful_new_PDFs':len(successful),'new_PDF_failures':len(failed),
        'old_complete_originals_reused':219,'complete_originals':219+len(successful),'missing_originals':len(missing),'new_PDF_pages':sum(r.get('pages') or 0 for r in records),
        'read_status_counts':dict(Counter(r['read_status'] for r in records)),
        'both_engines_blank_cover_PDFs':sum(all(v['characters']==0 for v in r['cover_text'].values()) for r in records),
        'both_engines_unique_matching_cover_PDFs':sum(all(v['identity_matches'] for v in r['cover_text'].values()) for r in records),
        'received_bytes':capture['received_bytes'],'notice_2021W50_same_bytes_as_source120':same_bytes,'notice_2021W50_new_attachment_followed':notice['followed'],
        'failure_groups':[{'returncode':k[0],'http_status':k[1],'error':k[2],'count':v} for k,v in Counter((r.get('returncode'),r.get('http_status'),r.get('curl_error')) for r in failed).items()]}
    assert len(inventory)==265 and len({r['period'] for r in inventory})==265 and metrics['complete_originals']+len(missing)==265
    write_json(OUT/'attachment-inventory.json',{'records':inventory,'projection_corrections':corrections,'source_ready_for_development':False})
    write_json(OUT/'content-review.json',{'metrics':metrics,'records':records,'missing_originals':missing,'projection_corrections':corrections,
        'additional_cover_review':read_json(OUT/'additional-cover-review.json') if (OUT/'additional-cover-review.json').exists() else None,
        'scope':'Every new PDF metadata and both page-text outputs checked mechanically; only fixed sample pages receive separate visual review. No claim of all-page manual reading or fullperiod field/firstvintage qualification.',
        'source_ready_for_development':False,'candidate_designed':False})
    shutil.copyfile(__file__,OUT/Path(__file__).name);print(json.dumps(metrics,ensure_ascii=False),flush=True)


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('action',choices=['render','inspect']);{'render':render,'inspect':inspect}[p.parse_args().action]()
