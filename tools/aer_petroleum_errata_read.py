"""Read original source97 workbooks without editing or recalculating them."""
from datetime import datetime,date
from pathlib import Path
import hashlib
import json
import shutil

from openpyxl import load_workbook

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'artifacts/aer-petroleum-errata-v1'


def value(v):
    return v.isoformat() if isinstance(v,(date,datetime)) else v


def main():
    receipt=json.loads((OUT/'capture-receipt.json').read_text(encoding='utf-8'))
    assert receipt['complete'] and receipt['calls']==3
    records=[]; reused={}
    for source in receipt['sources']:
        if source['status']!='received':
            records.append({'url':source['url'],'status':'unavailable','source':source}); continue
        path=OUT/source['file']; original=path.read_bytes(); sha=hashlib.sha256(original).hexdigest()
        assert sha==source['sha256']
        if sha in reused:
            records.append({'url':source['url'],'file':source['file'],'sha256':sha,'status':'same_bytes',
                'same_as':reused[sha],'current_byte_equivalence_not_historical_version_equivalence':True}); continue
        row={'url':source['url'],'file':source['file'],'sha256':sha}
        try:
            workbook=load_workbook(path,read_only=True,data_only=False,keep_links=True)
            cached=load_workbook(path,read_only=True,data_only=True,keep_links=True)
            sheets=[]; count=0
            for sheet in workbook.worksheets:
                assert sheet.max_row<=10000 and sheet.max_column<=256,'Workbook dimensions exceed bounded inspection'
                cached_values={cell.coordinate:value(cell.value) for cells_row in cached[sheet.title].iter_rows()
                    for cell in cells_row if cell.value is not None}
                cells=[]; visible_rows=[]
                for cells_row in sheet.iter_rows():
                    meaningful=[]
                    for cell in cells_row:
                        if cell.value is None: continue
                        count+=1; assert count<=50000,'Too many nonempty cells'
                        raw=value(cell.value); cv=cached_values.get(cell.coordinate)
                        cells.append({'cell':cell.coordinate,'value':raw,'data_type':cell.data_type,
                            'cached_value':cv,'number_format':cell.number_format})
                        meaningful.append({'cell':cell.coordinate,'value':raw})
                    if meaningful: visible_rows.append(meaningful)
                sheets.append({'name':sheet.title,'dimensions':sheet.calculate_dimension(),
                    'max_row':sheet.max_row,'max_column':sheet.max_column,'cells':cells,'rows':visible_rows})
            row.update(status='read',sheet_names=workbook.sheetnames,sheets=sheets,nonempty_cells=count,
                workbook_created=value(workbook.properties.created),workbook_modified=value(workbook.properties.modified),
                read_only=True,recalculated=False)
            workbook.close(); cached.close(); reused[sha]=source['file']
            assert path.read_bytes()==original
        except Exception as exc: row.update(status='inspection_failed',error_type=type(exc).__name__,error=str(exc)[:1000])
        records.append(row)
    result={'workbooks':records,'original_files_unchanged':True,'unique_workbooks_read':len(reused),
        'no_export_formula_calculation_or_source_refresh':True,
        'reader_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}
    (OUT/'workbook-inspection.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    shutil.copyfile(__file__,OUT/Path(__file__).name)
    for row in records:
        summary={k:v for k,v in row.items() if k!='sheets'}
        if row.get('sheets'):
            summary['sheet_rows']=[{'name':s['name'],'dimensions':s['dimensions'],'rows':s['rows'][:18]} for s in row['sheets']]
        print(json.dumps(summary,ensure_ascii=False),flush=True)


if __name__=='__main__': main()
