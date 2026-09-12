"""Conservative text-only extraction of original-report weekly surveillance fields."""
from decimal import Decimal
import re

LABELS={'tested':r'检测数','positive':r'阳性数\s*\(%\)','A':r'A\s*型','H1':r'A\s*\(H1N1\)\s*pdm09',
    'H3':r'A\s*\(H3N2\)','A_untyped':r'A\s*\(unsubtyped\)','B':r'B\s*型','B_untyped':r'B\s*未分系','Victoria':r'Victoria','Yamagata':r'Yamagata'}
CELL=r'\d+(?:\s*\(\s*\d+(?:\.\d+)?\s*%\s*\))?'


def compact(text):return re.sub(r'\s+','',text).replace('（','(').replace('）',')').replace('％','%')


def cell(value):
    raw=compact(value);m=re.fullmatch(r'(\d+)(?:\((\d+(?:\.\d+)?)%\))?',raw)
    return {'raw':raw,'count':int(m[1]),'printed_percent':m[2]}


def table_checks(rows):
    checks=[]
    for label,values in rows.items():
        counts=[x['count'] for x in values];checks.append({'kind':'regional_sum','row':label,'pass':counts[0]+counts[1]==counts[2]})
    for parent,children in [('positive',['A','B']),('A',['H1','H3','A_untyped']),('B',['B_untyped','Victoria','Yamagata'])]:
        if all(k in rows for k in [parent,*children]):
            for col in range(3):checks.append({'kind':'subtype_sum','row':parent,'region':col,'pass':rows[parent][col]['count']==sum(rows[k][col]['count'] for k in children)})
    for label,values in rows.items():
        denominator='tested' if label=='positive' else 'positive' if label in ['A','B'] else 'A' if label in ['H1','H3','A_untyped'] else 'B' if label in ['B_untyped','Victoria','Yamagata'] else None
        if denominator not in rows:continue
        for col,value in enumerate(values):
            printed=value['printed_percent'];den=rows[denominator][col]['count']
            if printed is None:continue
            decimals=len(printed.split('.')[1]) if '.' in printed else 0;tolerance=Decimal('0.5')*Decimal(10)**(-decimals)
            calculated=Decimal(value['count'])*100/Decimal(den) if den else None
            checks.append({'kind':'printed_percent','row':label,'region':col,'printed':printed,'denominator_row':denominator,'denominator':den,
                'calculated':str(calculated) if calculated is not None else None,'tolerance':str(tolerance),'pass':calculated is not None and abs(calculated-Decimal(printed))<=tolerance})
    return checks


def parse_engine(text,period):
    pages=text.replace('\r\n','\n').split('\n\f\n');tables=[];ili={'south':[],'north':[]};definitions=[];dates=[];scope=[]
    year=int(period[:4]);week=int(period[-2:]);expected=f'{year}年第{week}周'
    for i,page in enumerate(pages[:8]):
        normal=page.replace('（','(').replace('）',')').replace('％','%');c=compact(normal)
        if '表1流感样病例监测实验室检测结果' in c:
            rows={};ambiguous={};raw_matches={}
            for label,pattern in LABELS.items():
                matches=re.findall(r'^[ \t]*'+pattern+r'[ \t]+('+CELL+r')[ \t]+('+CELL+r')[ \t]+('+CELL+r')[ \t]*$',normal,re.M)
                unique={tuple(compact(v) for v in row) for row in matches};raw_matches[label]=[list(row) for row in matches]
                if len(unique)==1:rows[label]=[cell(v) for v in next(iter(unique))]
                elif len(unique)>1:ambiguous[label]=sorted(unique)
            checks=table_checks(rows)
            tables.append({'physical_page':i+1,'rows':rows,'ambiguous_rows':ambiguous,'raw_matches':raw_matches,'checks':checks,
                'complete':set(rows)==set(LABELS) and not ambiguous,'arithmetic_pass':bool(rows) and all(r['pass'] for r in checks),
                'table_week_labels':[int(w) for w in re.findall(r'第(\d+)周',c[:max(c.find('检测数'),0)+1])],
                'numeric_text_present':'检测数' in c})
        for region,cn in [('south','南方'),('north','北方')]:
            pattern=cn+r'省份哨点医院报告的ILI%为(\d+(?:\.\d+)?)%'
            for m in re.finditer(pattern,c):
                context=c[max(0,m.start()-100):m.end()+100];prefix=c[max(0,m.start()-100):m.start()]
                periods=re.findall(r'(20\d{2})年第(\d+)周',prefix)
                bound=bool(periods) and periods[-1]==(str(year),str(week))
                ili[region].append({'physical_page':i+1,'printed_percent':m[1],'context':context,'expected_period_in_context':bound})
        for m in re.finditer(re.escape(expected)+r'\((20\d{2})年(\d{1,2})月(\d{1,2})日[－—–-](20\d{2})年(\d{1,2})月(\d{1,2})日\)',c):
            dates.append({'physical_page':i+1,'parts':list(m.groups()),'raw':m[0]})
        for phrase in ['流感样病例占门急诊病例总数百分比','国家级哨点医院','未含港澳台地区','以CNIC复核结果为准','以实验日期统计']:
            if phrase in c:scope.append({'physical_page':i+1,'phrase':phrase})
        for m in re.finditer(r'.{0,60}(?:监测方案|监测系统|哨点医院|网络实验室).{0,100}',c):
            if any(t in m[0] for t in ['调整','增加','扩大','新冠','2023年']):definitions.append({'physical_page':i+1,'text':m[0]})
    selected={}
    for region,matches in ili.items():
        values={m['printed_percent'] for m in matches if m['expected_period_in_context']}
        selected[region]=next(iter(values)) if len(values)==1 else None
    return {'pages':len(pages),'tables':tables,'ILI_matches':ili,'ILI_selected':selected,'week_ranges':dates,'scope_markers':scope,'possible_definition_change_snippets':definitions,
        'ILI_denominator_counts':None,'ILI_denominator_boundary':'Only reported ILI percentages are extracted; absent raw visit counts are never reconstructed from percentages.'}


def compare_engines(results):
    selected=[]
    for engine in ['pypdf','pdfminer']:
        tables=results[engine]['tables'];selected.append(tables[0] if len(tables)==1 and tables[0]['complete'] else None)
    comparable=all(t is not None for t in selected)
    equal=comparable and selected[0]['rows']==selected[1]['rows']
    ili=results['pypdf']['ILI_selected'];ili_equal=ili==results['pdfminer']['ILI_selected'] and all(v is not None for v in ili.values())
    return {'complete_tables_both_engines':comparable,'table_values_equal':equal,'table_arithmetic_pass':bool(equal and all(t['arithmetic_pass'] for t in selected)),
        'ILI_equal_and_bound':ili_equal,'table_rows':selected[0]['rows'] if equal else None,'ILI_percent':ili if ili_equal else None,
        'numeric_field_extraction_agrees':bool(equal and all(t['arithmetic_pass'] for t in selected) and ili_equal),
        'weekly_fields_qualified':False,'first_vintage_qualified':False}
