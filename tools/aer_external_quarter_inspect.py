"""Parse original quarterly cells and retain publication/version differences."""
from decimal import Decimal
from html import unescape
from pathlib import Path
import json, re, shutil
from aer_external_quarter_source import ROOT, OUT, PREP, QUARTERS
from aer_fed_balance_inspect import Tables
from aer_external_income_review import xml_sheets
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json, write_json, file_hash

BOP_REL=[(r,[r+1,r+2],[1,1]) for r in [1,4,7,10,13,16,20]]+[(1,[4,13,16],[1,1,1]),(4,[7,10],[1,1]),(19,[20,23],[1,1]),(23,[24,25],[1,1]),(23,[26,39],[1,1]),(26,[27,30,33,36],[1]*4)]+[(r,[r+1,r+2],[1,1]) for r in [27,30,33,36]]+[(1,[19,40],[-1,-1])]
IIP_REL=[(1,[2,29],[1,-1]),(2,[3,12,15,16,23],[1]*5),(29,[30,39,42,43],[1]*4),
    (3,[4,5],[1,1]),(3,[6,9],[1,1]),(6,[7,8],[1,1]),(9,[10,11],[1,1]),(12,[13,14],[1,1]),
    (16,[17,18,19,20,21,22],[1]*6),(23,[24,25,26,27,28],[1]*5),
    (30,[31,32],[1,1]),(30,[33,36],[1,1]),(33,[34,35],[1,1]),(36,[37,38],[1,1]),(39,[40,41],[1,1]),(43,[44,45,46,47,48,49,50],[1]*7)]
IIP_MAP={1:5,2:6,3:7,12:16,13:17,14:22,15:35,16:40,23:99,29:105,30:106,39:115,40:116,41:121,42:134,43:139}
def norm(s): return re.sub(r'\s+','',unescape(s))
def strip(s): return unescape(re.sub(r'<[^>]+>','',s))
def number(s):
    t=norm(s).replace(',','').replace('−','-'); assert re.fullmatch(r'[+-]?\d+(?:\.\d+)?',t),s
    return Decimal(t)
def rounding(s): return Decimal('0.5').scaleb(-len(s.split('.')[-1]) if '.' in s else 0)
def coord(col,row):
    result=''
    while col: col,r=divmod(col-1,26); result=chr(65+r)+result
    return result+str(row)

def main():
    assert not (OUT/'artifact_bundle.json').exists() and not (OUT/'inspection.json').exists()
    plan={'driver_sha256':file_hash(Path(__file__)),'scope':'All original visible financial table cells; single quarters distinct from YTD; 21 BOP and 21 IIP originals.',
        'account_relations':{'bop':BOP_REL,'iip':IIP_REL},'rounding_tolerance':'Sum of half the last printed unit for every term; residuals retained even inside rounding bounds.',
        'version_comparison':'Original primary-income rows13-15 against current BOP54-56; 16 selected IIP fields against current corresponding rows. Original rounding half-unit only, never replace originals.',
        'bop_mapping':{13:54,14:55,15:56},'iip_mapping':IIP_MAP,'candidate_designed':False}
    plan=json.loads(json.dumps(plan))
    write_json(OUT/'inspection-plan-v2.json',plan); s=CentralStore(); obj=s.stage_object(OUT/'inspection-plan-v2.json'); s.register_objects([obj]); assert read_json(s.resolve(obj['sha256']))==plan
    calls=read_json(OUT/'network-calls.json')['calls']; assert len(calls)==43 and all(c['status']==200 and c.get('finished_at') for c in calls)
    articles=[]; tables=[]; accounting=[]; numerical=0; independent_text=0; clock_differences=[]
    for index,c in enumerate(calls):
        if c['kind']=='catalog': continue
        path=OUT/f'raw/{index:03}/decoded.html'; page=path.read_text(encoding='utf-8'); parser=Tables(); parser.feed(page)
        rawtables=list(re.finditer(r'<table\b[^>]*>.*?</table>',page,re.I|re.S)); assert len(rawtables)==len(parser.tables)
        release=re.search(r'var\s+RELEASETIME\s*=\s*"([^"]+)"',page)[1]; pub=re.search(r'<meta name="PubDate" content="([^"]+)"',page)[1]
        url_date='-'.join(re.search(r'/safe/(\d{4})/(\d{2})(\d{2})/',c['url']).groups())
        if release[:10]!=pub or release[:10]!=url_date: clock_differences.append({'url':c['url'],'release':release,'PubDate':pub,'url_date':url_date})
        article={'index':index,'kind':c['kind'],'quarter':c['quarter'],'url':c['url'],'source_ref':c['body_ref'],'release_time':release,'PubDate':pub,
            'url_date':url_date,'captured_at':c['finished_at'],'http_last_modified':c['http_last_modified'],'historical_available_at':None,'first_vintage_certified':False,'table_ids':[]}
        expected_rows=40 if c['kind']=='bop' else 50; currs=['CNY','USD','SDR'] if c['kind']=='bop' else ['USD','SDR']
        for tindex,(table,rawtable) in enumerate(zip(parser.tables,rawtables)):
            rows=table['rows']; regexrows=[]
            for match in re.finditer(r'<tr\b[^>]*>(.*?)</tr>',rawtable[0],re.I|re.S):
                regexrows.append([strip(x[1]) for x in re.finditer(r'<t[dh]\b[^>]*>(.*?)</t[dh]>',match[1],re.I|re.S)])
            assert len(regexrows)==len(rows)==expected_rows+1
            for parsed,raw in zip(rows,regexrows):
                assert [norm(v['text']) for v in parsed]==[norm(v) for v in raw]
                independent_text+=len(raw)
            assert all(len(row)==2+len(currs) for row in rows)
            headers=[norm(v['text']) for v in rows[0]]; assert headers[1]=='行次'
            assert all(label in headers[i+2] for i,label in enumerate(['亿元','亿美元','亿SDR'] if c['kind']=='bop' else ['亿美元','亿SDR']))
            prefix=norm(strip(page[:rawtable.start()]))
            if c['kind']=='bop':
                titles=list(re.finditer(r'(20\d{2})年(一季度|二季度|三季度|四季度|上半年|前三季度)?中国国际收支平衡表',prefix)); assert titles
                heading=titles[-1]; token=heading[2]; cumulative=token in [None,'上半年','前三季度']
                period=f'{heading[1]}Q'+str({'一季度':1,'二季度':2,'三季度':3,'四季度':4,'上半年':2,'前三季度':3,None:4}[token])
            else:
                titles=list(re.finditer(r'(20\d{2})年(?:(3|6|9|12)月)?末中国国际投资头寸表',prefix)); assert titles
                heading=titles[-1]; period=f'{heading[1]}Q{int(heading[2])//3 if heading[2] else 4}'; cumulative=False
            assert period==c['quarter']
            entry={'id':f'{index:03}-{tindex}','article_index':index,'kind':c['kind'],'quarter':period,'cumulative':cumulative,'heading':heading[0],
                'source_ref':c['body_ref'],'source_table_index':tindex,'headers':headers,'currencies':currs,'rows':[]}
            for row,rawrow in zip(rows[1:],regexrows[1:]):
                rn=int(norm(row[1]['text'])); values={}
                for currency,cell,raw in zip(currs,row[2:],rawrow[2:]):
                    value=number(cell['text']); assert value==number(raw)
                    values[currency]={'printed':cell['text'],'value':str(value),'half_unit':str(rounding(str(value)))}; numerical+=1
                entry['rows'].append({'row_number':rn,'label':row[0]['text'],'values':values})
            assert [r['row_number'] for r in entry['rows']]==list(range(1,expected_rows+1))
            tablemap={r['row_number']:r for r in entry['rows']}
            for currency in currs:
                for target,parts,signs in (BOP_REL if c['kind']=='bop' else IIP_REL):
                    items=[tablemap[r]['values'][currency] for r in [target]+parts]
                    delta=Decimal(items[0]['value'])-sum((Decimal(v['value'])*sign for v,sign in zip(items[1:],signs)),Decimal(0)); tol=sum((Decimal(v['half_unit']) for v in items),Decimal(0))
                    accounting.append({'table_id':entry['id'],'currency':currency,'target':target,'parts':parts,'signs':signs,'residual':str(delta),'rounding_bound':str(tol),'passed':abs(delta)<=tol})
            tables.append(entry); article['table_ids'].append(entry['id'])
        assert sum(not t['cumulative'] for t in tables if t['article_index']==index)==1
        article['investment_income_rows']=[r['label'] for t in tables if t['article_index']==index for r in t['rows'] if '投资收益' in norm(r['label'])]
        article['revision_note_present']='采用修订机制' in norm(''.join(parser.text))
        assert article['revision_note_present']; articles.append(article)
    assert len(articles)==42 and all(sorted(a['quarter'] for a in articles if a['kind']==kind)==QUARTERS for kind in ['bop','iip'])
    assert numerical==6420 and len(tables)==57 and not any(a['investment_income_rows'] for a in articles)
    write_json(OUT/'original-articles.json',articles); write_json(OUT/'original-tables.json',tables); write_json(OUT/'original-accounting.json',accounting)
    # Original single-quarter totals versus each original YTD table, not a reconstructed replacement series.
    quarterly={t['quarter']:t for t in tables if t['kind']=='bop' and not t['cumulative']}; ytd=[]
    for t in [t for t in tables if t['kind']=='bop' and t['cumulative']]:
        periods=[f'{t["quarter"][:4]}Q{q}' for q in range(1,int(t['quarter'][-1])+1)]
        for row in t['rows']:
            for currency,value in row['values'].items():
                components=[quarterly[p]['rows'][row['row_number']-1]['values'][currency] for p in periods]
                delta=Decimal(value['value'])-sum((Decimal(v['value']) for v in components),Decimal(0)); tol=sum((Decimal(v['half_unit']) for v in components),Decimal(value['half_unit']))
                ytd.append({'table_id':t['id'],'quarter':t['quarter'],'currency':currency,'row':row['row_number'],'original_ytd':value['value'],
                    'original_quarter_sum':str(Decimal(value['value'])-delta),'residual':str(delta),'rounding_bound':str(tol),'passed':abs(delta)<=tol})
    write_json(OUT/'original-quarter-ytd-comparison.json',ytd)
    # Independently read the current raw workbook; do not use current values to fill original pages.
    books={'bop':xml_sheets(OUT/'inputs/source156/raw/004/response.body'),'iip':xml_sheets(OUT/'inputs/source156/raw/005/response.body')}; comparisons=[]
    names={'CNY':'季度BOP（人民币）','USD':'季度BOP（美元）','SDR':'季度BOP（SDR）'}
    for t in [t for t in tables if not t['cumulative']]:
        mapping={13:54,14:55,15:56} if t['kind']=='bop' else IIP_MAP
        for currency in t['currencies']:
            sheet=books[t['kind']][names[currency] if t['kind']=='bop' else f'季度IIP({"美元" if currency=="USD" else "SDR"})']
            headerrow=4 if t['kind']=='bop' else 3
            year=int(t['quarter'][:4]); q=int(t['quarter'][-1]); period=t['quarter'] if t['kind']=='bop' else f'{year}年{str(q*3)+"月" if q<4 else ""}末'
            matches=[c for c,x in sheet.items() if re.fullmatch(r'[A-Z]+'+str(headerrow),c) and x['value']==period]; assert len(matches)==1
            col=re.match(r'[A-Z]+',matches[0])[0]
            for oldrow,newrow in mapping.items():
                original=t['rows'][oldrow-1]; value=original['values'][currency]; current=sheet[col+str(newrow)]; assert current['raw'] is not None and not current['formula']
                delta=Decimal(current['raw'])-Decimal(value['value']); tolerance=Decimal(value['half_unit'])
                comparisons.append({'table_id':t['id'],'kind':t['kind'],'quarter':t['quarter'],'currency':currency,'original_row':oldrow,'original_label':original['label'],
                    'current_cell':col+str(newrow),'current_label':sheet['A'+str(newrow)]['value'],'original':value['value'],'current_raw':current['raw'],
                    'residual_current_minus_original':str(delta),'original_rounding_bound':str(tolerance),'within_rounding':abs(delta)<=tolerance})
    assert len(comparisons)==861; write_json(OUT/'current-version-comparison.json',comparisons)
    summary={'articles':len(articles),'quarters':len(QUARTERS),'tables':len(tables),'bop_single_quarter_tables':len(quarterly),'bop_cumulative_tables':len(ytd)//120,'IIP_tables':21,
        'original_numeric_cells':numerical,'independent_text_cells':independent_text,'new_GETs':len(calls),'raw_bytes':sum(c['byte_size'] for c in calls),
        'account_checks':len(accounting),'account_outside_rounding':sum(not c['passed'] for c in accounting),'nonzero_account_residuals':sum(Decimal(c['residual'])!=0 for c in accounting),
        'original_ytd_checks':len(ytd),'original_ytd_outside_rounding':sum(not c['passed'] for c in ytd),'current_version_checks':len(comparisons),
        'current_version_differences':{kind:sum(c['kind']==kind and not c['within_rounding'] for c in comparisons) for kind in ['bop','iip']},
        'clock_differences':clock_differences,'original_investment_income_tables':0,'original_primary_income_quarters':21,'original_IIP_quarters':21,
        'first_vintage_proven':False,'full_Base_prepared':False,'source_ready_for_new_design':False,'candidate_designed':False}
    write_json(OUT/'inspection.json',summary)
    review={'status':'inconclusive','candidate_designed':False,'source_ready_for_new_design':False,'new_accounts':0,
        'observed':f"43 successful GETs acquired 42 formal quarterly originals for 2021Q1 through 2026Q1. 57 inline tables and 6420 numeric cells independently parsed. Account checks {summary['account_checks']}, outside rounding {summary['account_outside_rounding']}; current-version differences {summary['current_version_differences']}.",
        'explanation':'Original BOP tables provide primary income, not investment-income subdivisions; all 21 IIP originals provide position details. Original publication clocks and current-capture versions remain distinct. Accounting, YTD and revision differences are retained; full actual Base dependencies and historical first-vintage evidence are unqualified.',
        'memory_application':read_json(PREP/'preflight.json')['memory_application'],
        'failure_boundary':'Source inventory is not an economic negative result or A214 design permission. Investment income is not primary income; IIP changes are not measured capital transactions or returns. SOURCE156 direct/non-direct historical gaps, H63 missing originals, R08/A203 failures and all scientific gates remain. No current revised values replace original fields.',
        'next_action':'Review exact original accounting/clock exceptions and freeze the genuinely complete original primary-income/position field scope and version assumption. Restore actual 44-carrier full Base inputs and verify daily preparation before any new mechanism design; obtain additional original details only if required, without relabeling primary income as investment income.',
        'reopen_condition':'Same central lane with no active lease or pending duplicate, bounded source/input continuation preserving old gaps; explicit raw field/unit/clock definitions and actual full Base preparation required before A214.'}
    write_json(OUT/'review.json',review)
    for name in ['aer_external_quarter_inspect.py','aer_fed_balance_inspect.py','aer_external_income_review.py']:
        dest=OUT/'analysis-code'/name; dest.parent.mkdir(exist_ok=True); shutil.copyfile(ROOT/'tools'/name,dest)
    print(json.dumps(summary,ensure_ascii=False),flush=True)

if __name__=='__main__': main()
