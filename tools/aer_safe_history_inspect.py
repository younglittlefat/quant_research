"""Full monthly-original field/clock inspection, retaining all version differences."""
from collections import Counter
from decimal import Decimal
from pathlib import Path
import json
import re
import shutil

from aer_safe_history_source import ROOT, OUT, PREP, MONTHS, ref
from aer_safe_history_supplement import TITLE
from aer_safe_monthly_inspect import NUM, UNIT, ROW
from aer_safe_monthly_verify import Visible
from quant_research.adapters.storage import read_json, write_json, file_hash


def inspect():
    assert not (OUT/'full-monthly-inventory.json').exists()
    pf=read_json(PREP/'preflight.json');calls=read_json(OUT/'network-calls.json')['calls'];assert all(c.get('finished_at') for c in calls)
    prior_dir=OUT/'inputs/source153';prior=read_json(prior_dir/'monthly-release-inventory.json')['articles']
    old_calls=read_json(prior_dir/'network-calls.json')['calls'];selected=[];acquisition_gaps=[]
    for month in MONTHS:
        if month in pf['retained_national_months']:
            a=next(a for a in prior if a['month']==month and a['source_scope']=='national')
            c=next(c for c in old_calls if c.get('url')==a['url']);selected.append((prior_dir,c,'source153'))
        else:
            found=[c for c in calls if c['kind']=='monthly' and c['month']==month and c.get('status')==200 and c.get('html_projection')]
            if len(found)==1:selected.append((OUT,found[0],'source154'))
            else:acquisition_gaps.append({'month':month,'reason':'No unique successful main-site original in the frozen acquisition.'})
    panels=read_json(prior_dir/'inputs/source152/current-monthly-inventory.json')['panels']
    current={(p['table'],p['currency'],r['month']):(p,r) for p in panels for r in p['rows']}
    articles=[];comparisons=[];accounting=[];gaps=[];independent_values=0
    for folder,call,origin in selected:
        proj=folder/call['html_projection'];original=proj.parent/'response.body';assert file_hash(original)==call['body_ref']['sha256']
        raw=original.read_bytes().decode('utf-8');html=(proj.parent/'decoded.html').read_text(encoding='utf-8')
        compact=re.sub(r'\s+','',read_json(proj)['text']);visible=Visible();visible.feed(raw);independent=re.sub(r'\s+','', ''.join(visible.parts))
        year,month=map(int,call['month'].split('-'));titles={m.group(0) for m in TITLE.finditer(compact) if int(m.group(1))==year and int(m.group(2))==month}
        assert len(titles)==1,(call['month'],titles)
        title=titles.pop();assert title in independent and f'{year}年{month}月，银行结汇' in compact
        body=compact.split('统计数据显示，',1)[1].split('附：',1)[0];assert body in independent
        release=re.findall(r'var\s+RELEASETIME\s*=\s*"([^"]*)"',html);display=re.findall(r'发布日期[：:]([0-9-]{10})',compact)
        assert len(release)==1 and release[0] and len(set(display))==1 and display[0] in independent
        path=re.search(r'/safe/(\d{4})/(\d{2})(\d{2})/',call['url']);assert path
        path_date='-'.join(path.groups())
        definitions=compact.split('附：',1)[1].split('/*',1)[0]
        article={'month':call['month'],'url':call['url'],'source_origin':origin,'source_scope':'national','title':title,
            'original_ref':ref(original),'capture_original_ref':call['body_ref'],'projection_ref':ref(proj),'body':body,'definitions':definitions,
            'release_time_field':release[0],'display_publication_date':display[0],'url_path_date':path_date,
            'path_date_equals_display':path_date==display[0],'release_date_equals_display':release[0][:10]==display[0],
            'http_last_modified':call['http_last_modified'],'captured_at':call['started_at'],
            'first_vintage_certified':False,'monthly_available_at':None,'own_page_clock_only':True,
            'domestic_nonresident_receipts_included_in_definition':'发生的境内收付款' in definitions,'values':[]}
        for accumulated in [False,True]:
            prefix='累计' if accumulated else '';expected=0 if accumulated and month==1 else 2
            patterns={'conversion':rf'银行{prefix}结汇{NUM}{UNIT}，{prefix}售汇{NUM}\2(?:，{prefix}结售汇(顺差|逆差){NUM}\2)?',
                'cross_border':rf'银行代客{prefix}涉外收入{NUM}{UNIT}，{prefix}对外付款{NUM}\2(?:，{prefix}涉外收付款(顺差|逆差){NUM}\2)?'}
            for table,pattern in patterns.items():
                matches=list(re.finditer(pattern,body))
                if len(matches)!=expected or len({m.group(2) for m in matches})!=expected:
                    gaps.append({'month':call['month'],'table':table,'accumulated':accumulated,'actual_matches':len(matches),'expected':expected,'original_ref':ref(original)})
                    continue
                for match in matches:
                    currency='USD' if match.group(2)=='亿美元' else 'CNY';printed=[match.group(1),match.group(3)]
                    if match.group(5) is not None:printed.append(('-' if match.group(4)=='逆差' else '')+match.group(5))
                    if len(printed)==3:
                        residual=Decimal(printed[0])-Decimal(printed[1])-Decimal(printed[2]);tol=sum(Decimal(1).scaleb(Decimal(v).as_tuple().exponent)/2 for v in printed)
                        accounting.append({'month':call['month'],'table':table,'currency':currency,'accumulated':accumulated,
                            'printed_values':printed,'residual':str(residual),'tolerance':str(tol),'passed':abs(residual)<=tol})
                    for i,value in enumerate(printed):
                        rownum=ROW[table][i];tol=Decimal(1).scaleb(Decimal(value).as_tuple().exponent)/2
                        scope=[f'{year}-{n:02}' for n in range(1,month+1)] if accumulated else [call['month']]
                        consumed=[{'month':r['month'],'row':rownum,'column':r['source_column'],'original_ref':panel['original_ref'],
                            'sheet':panel['sheet'],'field':r['fields'][str(rownum)]} for panel,r in [current[(table,currency,mo)] for mo in scope]]
                        total=sum(Decimal(str(c['field']['value'])) for c in consumed);residual=total-Decimal(value)
                        item={'month':call['month'],'table':table,'currency':currency,'accumulated':accumulated,'source_row':rownum,
                            'printed_value':value,'unit':match.group(2),'matched_span':match.group(0),'span_start':match.start(),'span_end':match.end(),
                            'current_value':str(total),'current_minus_published':str(residual),'rounding_half_unit':str(tol),'within_printed_rounding':abs(residual)<=tol,
                            'original_ref':ref(original),'current_cells':consumed}
                        label={'conversion':{5:'结汇',15:'售汇',25:'结售汇(?:顺差|逆差)'},'cross_border':{5:'涉外收入',23:'对外付款',41:'涉外收付款(?:顺差|逆差)'}}[table][rownum]
                        found=re.findall(label+r'([0-9]+(?:\.[0-9]+)?)'+match.group(2),match.group(0));assert len(found)==1
                        independent_value=('-' if rownum in [25,41] and '逆差' in match.group(0) else '')+found[0]
                        assert independent_value==value and match.group(0) in independent;independent_values+=1
                        article['values'].append(item);comparisons.append(item)
        articles.append(article)
    old_equivalence=[];branch_comparison=[]
    def key(v):return (v['table'],v['currency'],v['accumulated'],v['source_row'])
    for old in prior:
        new=next((a for a in articles if a['month']==old['month']),None)
        if new is None:continue
        x={key(v):v for v in old['values']};y={key(v):v for v in new['values']}
        same=set(x)==set(y) and all(x[k]['printed_value']==y[k]['printed_value'] and Decimal(x[k]['current_value'])==Decimal(y[k]['current_value']) for k in x)
        row={'month':old['month'],'old_url':old['url'],'national_url':new['url'],'old_release':old['release_time_field'],
            'national_release':new['release_time_field'],'numeric_fields':len(x),'printed_and_current_values_equal':same}
        if old['source_scope']=='national':assert same and old['release_time_field']==new['release_time_field'];old_equivalence.append(row)
        else:branch_comparison.append(row)
    cumulative=[]
    for a in articles:
        for v in a['values']:
            if not v['accumulated']:continue
            prior_values=[x for p in articles if p['month'][:4]==a['month'][:4] and p['month']<=a['month'] for x in p['values'] if not x['accumulated'] and key(x)[:2]==key(v)[:2] and x['source_row']==v['source_row']]
            if len(prior_values)!=int(a['month'][5:]):continue
            total=sum(Decimal(x['printed_value']) for x in prior_values);residual=total-Decimal(v['printed_value']);tol=Decimal(v['rounding_half_unit'])+sum(Decimal(x['rounding_half_unit']) for x in prior_values)
            cumulative.append({'month':a['month'],'table':v['table'],'currency':v['currency'],'source_row':v['source_row'],'original_months':len(prior_values),
                'sum_original_monthly':str(total),'original_cumulative':v['printed_value'],'residual':str(residual),'tolerance':str(tol),'within_combined_rounding':abs(residual)<=tol})
    write_json(OUT/'full-monthly-inventory.json',{'articles':articles,'acquisition_gaps':acquisition_gaps,'field_gaps':gaps,
        'first_vintage_certified':False,'full_historical_input_admitted':False,'code_ref':ref(__file__)})
    write_json(OUT/'published-current-comparison.json',{'checks':comparisons,'differences':[r for r in comparisons if not r['within_printed_rounding']]})
    write_json(OUT/'original-accounting.json',{'checks':accounting,'failures':[r for r in accounting if not r['passed']]})
    write_json(OUT/'original-cumulative-comparison.json',{'checks':cumulative,'differences':[r for r in cumulative if not r['within_combined_rounding']]})
    write_json(OUT/'source153-equivalence.json',{'retained_national':old_equivalence,'branch_to_national':branch_comparison,
        'old_source153_reports_unchanged':True,'old_source152_differences_preserved':True})
    summary={'articles':len(articles),'new_originals':sum(a['source_origin']=='source154' for a in articles),'restored_national':len(old_equivalence),
        'new_requests':len(calls),'catalog_requests':sum(c['kind']=='catalog' for c in calls),'new_successful_originals':sum(c['kind']=='monthly' and c.get('status')==200 for c in calls),
        'transport_failures':[{'url':c['url'],'kind':c['kind'],'error_type':c.get('error_type')} for c in calls if c.get('status')=='transport_failed'],
        'received_bytes':sum(c.get('byte_size',0) for c in calls),'monthly_values':sum(not r['accumulated'] for r in comparisons),'cumulative_values':sum(r['accumulated'] for r in comparisons),
        'independently_verified_values':independent_values,'acquisition_gaps':acquisition_gaps,'field_gaps':gaps,
        'current_differences':dict(Counter(('cumulative' if r['accumulated'] else 'monthly')+':'+r['table']+':'+r['currency'] for r in comparisons if not r['within_printed_rounding'])),
        'original_accounting_checks':len(accounting),'original_accounting_failures':sum(not r['passed'] for r in accounting),
        'cumulative_checks':len(cumulative),'cumulative_differences':sum(not r['within_combined_rounding'] for r in cumulative),
        'branch_comparison':branch_comparison,'clock_path_disagreements':[{'month':a['month'],'url_path_date':a['url_path_date'],'release':a['release_time_field']} for a in articles if not a['path_date_equals_display']],
        'clock_display_disagreements':[a['month'] for a in articles if not a['release_date_equals_display']],
        'domestic_nonresident_definition_articles':sum(a['domestic_nonresident_receipts_included_in_definition'] for a in articles),
        'monthly_first_vintage_certified':0,'source_ready_for_new_design':False}
    write_json(OUT/'inspection-summary.json',summary);shutil.copyfile(__file__,OUT/Path(__file__).name)
    print(json.dumps(summary,ensure_ascii=False))


if __name__=='__main__':inspect()
