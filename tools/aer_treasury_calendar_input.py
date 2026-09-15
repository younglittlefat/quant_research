"""Read original ordinary-coupon schedules with explicit publication boundaries."""
from copy import deepcopy
from datetime import date, datetime
from pathlib import Path
import re
import xml.etree.ElementTree as E
import zipfile

W={'w':'http://schemas.openxmlformats.org/wordprocessingml/2006/main'}
WP='{'+W['w']+'}'


def text(value):
    if value is None:return ''
    if isinstance(value,float) and value.is_integer():return str(int(value))
    return re.sub(r'\s+','',str(value))


def docx_tables(path):
    """Expand only explicit Word table merges; ordinary blank cells stay blank."""
    with zipfile.ZipFile(path) as z:body=E.fromstring(z.read('word/document.xml')).find('w:body',W)
    tables=[];heading=''
    for element in body:
        if element.tag==WP+'p':
            value=''.join(t.text or '' for t in element.findall('.//w:t',W))
            if re.search(r'表\s*\d',value):heading=value
            continue
        if element.tag!=WP+'tbl':continue
        rows=[];anchors=[];above={}
        for ri,tr in enumerate(element.findall('w:tr',W)):
            row=[];origins=[];ci=0;next_above={}
            for tc in tr.findall('w:tc',W):
                value=''.join(t.text or '' for t in tc.findall('.//w:t',W))
                span=tc.find('w:tcPr/w:gridSpan',W);span=int(span.get(WP+'val')) if span is not None else 1
                merge=tc.find('w:tcPr/w:vMerge',W);origin=[ri,ci]
                if merge is not None and merge.get(WP+'val')!='restart':
                    assert ci in above, 'Word merge without a preceding anchor'
                    assert not text(value), 'Word continuation unexpectedly contains text'
                    value,origin=above[ci]
                for offset in range(span):
                    row.append(value);origins.append(origin)
                    if merge is not None:next_above[ci+offset]=(value,origin)
                ci+=span
            rows.append(row);anchors.append(origins);above=next_above
        title=heading
        if rows and len(set(text(v) for v in rows[0]))==1 and '表' in text(rows[0][0]):title=rows[0][0]
        tables.append({'title':title,'rows':rows,'anchors':anchors,'table_index':len(tables),'format':'docx'})
        heading=''
    return tables


def column_number(label):
    n=0
    for c in label:n=n*26+ord(c)-ord('A')+1
    return n-1


def sheet_tables(projection):
    """Use verified read-only XLS/XLSX decoding, retaining original merge anchors."""
    tables=[]
    for s in projection['sheets']:
        rows=[[c.get('value') for c in r] for r in s['rows']]
        origins=[[[r,c] for c in range(len(row))] for r,row in enumerate(rows)]
        for merge in s['merged_cells']:
            if isinstance(merge,str):
                m=re.fullmatch(r'([A-Z]+)(\d+):([A-Z]+)(\d+)',merge)
                assert m,merge
                r0,r1=int(m[2])-1,int(m[4]);c0,c1=column_number(m[1]),column_number(m[3])+1
            else:r0,r1,c0,c1=merge
            value=rows[r0][c0]
            for r in range(r0,r1):
                for c in range(c0,c1):
                    assert (r==r0 and c==c0) or text(rows[r][c])=='', 'Excel merge contains a second value'
                    rows[r][c]=value;origins[r][c]=[r0,c0]
        headings=[text(r[0]) for r in rows[:5] if r and re.match(r'表\d',text(r[0]))]
        assert len(headings)==1,(s['name'],headings)
        tables.append({'title':headings[0],'rows':rows,'anchors':origins,'table_index':len(tables),
            'sheet_name':s['name'],'format':projection.get('parser','xlsx'),'raw_projection':projection['file']})
    return tables


def family(title):
    if '特别' in title:return 'special_coupon'
    if '储蓄' in title:return 'savings'
    if '贴现' in title or '短期国债' in title:return 'bill'
    if any(t in title for t in ['附息国债','关键期限国债','超长期一般国债',
        '记账式附息（关键期限）国债','记账式附息（超长期）国债']):return 'ordinary_coupon'
    return 'mixed_or_unknown'


def planned_date(value,quarter):
    raw=text(value)
    if raw in ['待定','待通知','另行通知']:return None
    if re.match(r'^20\d{2}-\d{2}-\d{2}',raw):result=date.fromisoformat(raw[:10])
    else:
        m=re.fullmatch(r'(\d{1,2})月(\d{1,2})日',raw)
        if not m:raise ValueError('Unknown literal date: '+raw)
        result=date(int(quarter[:4]),int(m[1]),int(m[2]))
    if f'{result.year}Q{(result.month-1)//3+1}'!=quarter:
        raise ValueError('Date year/quarter differs from document; never shift it silently: '+raw)
    return result.isoformat()


def ordinary_coupon_rows(quarter,tables,document_sha256):
    events=[];audit=[];errors=[]
    for table in tables:
        rows=table['rows'];title=text(table['title']);table_family=family(title)
        headers=[i for i,r in enumerate(rows) if any('招标' in text(c) for c in r) and any('期限' in text(c) for c in r)]
        if table_family in ['bill','savings','special_coupon']:
            audit.append({'table_index':table['table_index'],'title':title,'family':table_family,'consumed':False});continue
        if len(headers)!=1:
            errors.append({'table_index':table['table_index'],'title':title,'error':'No unique issuance header','matches':headers});continue
        hi=headers[0];header=[text(c) for c in rows[hi]]
        fields={name:next((i for i,c in enumerate(header) if pattern(c)),None) for name,pattern in {
            'term':lambda c:'期限' in c,'date':lambda c:'招标' in c,
            'kind':lambda c:'新发/续发' in c or '首发/续发' in c,
            'payment':lambda c:'付息方式' in c,'month':lambda c:c=='月份'}.items()}
        category=0 if header[0]=='品种' else None
        if any(v is None for v in fields.values()):
            errors.append({'table_index':table['table_index'],'title':title,'error':'Missing coupon field','fields':fields});continue
        if table_family=='mixed_or_unknown' and category is None:
            errors.append({'table_index':table['table_index'],'title':title,'error':'Coupon family not explicit'});continue
        count=0;other_count=0
        for ri,row in enumerate(rows[hi+1:],hi+1):
            if not any(text(v) for v in row):continue
            if category is not None and family(text(row[category]))!='ordinary_coupon':other_count+=1;continue
            if any(i>=len(row) for i in fields.values()):
                errors.append({'table_index':table['table_index'],'row':ri,'error':'Short data row','raw':row});continue
            raw={name:row[ci] for name,ci in fields.items()}
            try:
                term=text(raw['term']);match=re.fullmatch(r'(\d+)(?:年)?',term)
                if not match:raise ValueError('Unknown coupon term: '+term)
                term_years=int(match[1]);assert term_years>0
                day=planned_date(raw['date'],quarter)
                kind=text(raw['kind']);assert kind in ['首发','新发','续发'],kind
                payment=text(raw['payment']);assert payment in ['按年付息','每年付息一次','按半年付息'],payment
                month=int(text(raw['month']).removesuffix('月'))
                assert (month-1)//3+1==int(quarter[-1])
                if day is not None:assert date.fromisoformat(day).month==month
                event={'quarter':quarter,'family':'ordinary_coupon','planned_month':month,
                    'tenor_years':term_years,'planned_auction_date':day,'date_status':'scheduled' if day else 'tentative',
                    'issue_kind':'first' if kind in ['首发','新发'] else 'reopening',
                    'payment_frequency_per_year':2 if payment=='按半年付息' else 1,
                    'document_sha256':document_sha256,'table_index':table['table_index'],'table_title':title,
                    'source_row_zero_based':ri,'raw_fields':raw,
                    'field_cell_anchors':{n:table['anchors'][ri][ci] for n,ci in fields.items()}}
                event['event_id']=quarter+':'+str(table['table_index'])+':'+str(ri)
                events.append(event);count+=1
            except (ValueError,AssertionError) as exc:
                errors.append({'table_index':table['table_index'],'row':ri,'raw_fields':raw,'error':str(exc) or type(exc).__name__})
        audit.append({'table_index':table['table_index'],'title':title,'family':table_family,
            'consumed':True,'parsed_coupon_rows':count,'other_family_rows':other_count})
    if not events:errors.append({'quarter':quarter,'error':'No ordinary coupon rows'})
    keys=[(e['planned_auction_date'],e['tenor_years'],e['issue_kind']) for e in events if e['planned_auction_date']]
    if len(set(keys))!=len(keys):errors.append({'quarter':quarter,'error':'Duplicate ordinary coupon event'})
    return events,audit,errors


class AnnouncedCalendar:
    """A missing publication is unknown; a published schedule may list zero events."""
    def __init__(self,quarters,events):
        self.quarters=deepcopy(quarters);self.events=deepcopy(events)

    def for_date(self,formation_close,event_date):
        d=date.fromisoformat(event_date);quarter=f'{d.year}Q{(d.month-1)//3+1}'
        doc=self.quarters.get(quarter)
        if doc is None:return {'known':False,'reason':'quarter_outside_source_scope','rows':None}
        if datetime.fromisoformat(formation_close)<=datetime.fromisoformat(doc['available_after']):
            return {'known':False,'reason':'publication_not_yet_available','rows':None}
        if doc.get('input_errors'):
            return {'known':False,'reason':'source_parse_error','rows':None}
        current=[e for e in self.events if e['quarter']==quarter]
        tentative=[e['event_id'] for e in current if e['planned_month']==d.month and e['date_status']=='tentative']
        if tentative:return {'known':False,'reason':'tentative_ordinary_coupon_date','rows':None,'tentative_event_ids':tentative}
        return {'known':True,'reason':'published_initial_schedule','rows':deepcopy([e for e in current if e['planned_auction_date']==event_date]),
            'document_sha256':doc['document_sha256'],'available_after':doc['available_after']}
