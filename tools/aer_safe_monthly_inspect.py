"""Read actual monthly-release labels/clocks and compare, without revising originals."""
from collections import Counter
from decimal import Decimal
from pathlib import Path
import json
import re
import shutil

from aer_safe_monthly_source import OUT, PREP, MONTHS, ref
from quant_research.adapters.storage import read_json, write_json

NUM = r'([0-9]+(?:\.[0-9]+)?)'
UNIT = r'(亿元人民币|亿美元)'
ROW = {'conversion':[5,15,25],'cross_border':[5,23,41]}


def inspect():
    assert not (OUT/'monthly-release-inventory.json').exists()
    calls = read_json(OUT/'network-calls.json')['calls']; assert len(calls) == 43 and all(c.get('finished_at') for c in calls)
    gets = [c for c in calls if c['kind'] == 'GET'];assert len(gets) == 24 and all(c['status'] == 200 for c in gets)
    panels = read_json(OUT/'inputs/source152/current-monthly-inventory.json')['panels']
    current = {(p['table'],p['currency'],r['month']):(p,r) for p in panels for r in p['rows']}
    regional = read_json(OUT/'inputs/source152/regional-reconciliation.json')
    articles = []; comparisons = []; accounting = []; region_comparisons = []; cumulative_comparisons = []
    for call in gets:
        if '/index' in call['url']:continue
        p = OUT/call['html_projection']; html = (p.parent/'decoded.html').read_text(encoding='utf-8')
        plain = read_json(p)['text']; compact = re.sub(r'\s+','',plain)
        year,month = map(int,call['month'].split('-')); title = f'国家外汇管理局公布{year}年{month}月银行结售汇和银行代客涉外收付款数据'
        assert title in compact and f'{year}年{month}月，银行结汇' in compact
        body = compact.split('统计数据显示，',1)[1].split('附：',1)[0]
        release = re.findall(r'var\s+RELEASETIME\s*=\s*"([^"]*)"',html);assert len(release) == 1 and release[0]
        display = re.findall(r'发布日期[：:]([0-9-]{10})',compact); assert len(set(display)) == 1
        article = {'month':call['month'],'url':call['url'],'original_ref':call['body_ref'],'projection_ref':ref(p),
            'title':title,'source_scope':'national' if '/safe/' in call['url'] else 'official_branch_republication',
            'release_time_field':release[0],'display_publication_date':display[0],'http_last_modified':call['http_last_modified'],
            'captured_at':call['started_at'],'first_vintage_certified':False,'monthly_available_at':None,
            'own_page_clock_only':True,'body':body,'values':[]}
        definitions = compact.split('附：',1)[1].split('/*',1)[0]
        article['definitions'] = definitions
        article['domestic_nonresident_receipts_included_in_definition'] = '发生的境内收付款' in definitions
        for accumulated in [False,True]:
            prefix = '累计' if accumulated else ''
            patterns = {
                'conversion':rf'银行{prefix}结汇{NUM}{UNIT}，{prefix}售汇{NUM}\2(?:，{prefix}结售汇(顺差|逆差){NUM}\2)?',
                'cross_border':rf'银行代客{prefix}涉外收入{NUM}{UNIT}，{prefix}对外付款{NUM}\2(?:，{prefix}涉外收付款(顺差|逆差){NUM}\2)?'}
            expected = 0 if accumulated and month == 1 else 2
            for table, pattern in patterns.items():
                matches = list(re.finditer(pattern,body)); assert len(matches) == expected,(call['month'],table,accumulated,len(matches))
                assert len({m.group(2) for m in matches}) == expected
                for m in matches:
                    currency = 'USD' if m.group(2) == '亿美元' else 'CNY'
                    printed = [m.group(1),m.group(3)]
                    if m.group(5) is not None:printed.append(('-' if m.group(4) == '逆差' else '')+m.group(5))
                    if len(printed) == 3:
                        residual = Decimal(printed[0])-Decimal(printed[1])-Decimal(printed[2])
                        tolerance = sum(Decimal(1).scaleb(Decimal(v).as_tuple().exponent)/2 for v in printed)
                        accounting.append({'month':call['month'],'table':table,'currency':currency,'accumulated':accumulated,
                            'printed_values':printed,'residual':str(residual),'tolerance':str(tolerance),'passed':abs(residual)<=tolerance})
                    for i,value in enumerate(printed):
                        rownum = ROW[table][i]; tol = Decimal(1).scaleb(Decimal(value).as_tuple().exponent)/2
                        scope = [f'{year}-{n:02}' for n in range(1,month+1)] if accumulated else [call['month']]
                        pairs = [current[(table,currency,mo)] for mo in scope]
                        consumed = [{'month':r['month'],'row':rownum,'column':r['source_column'],'original_ref':panel['original_ref'],
                            'sheet':panel['sheet'],'field':r['fields'][str(rownum)]} for panel,r in pairs]
                        actual = sum(Decimal(str(c['field']['value'])) for c in consumed)
                        residual = actual-Decimal(value)
                        item = {'month':call['month'],'table':table,'currency':currency,'accumulated':accumulated,
                            'source_row':rownum,'printed_value':value,'unit':m.group(2),'matched_span':m.group(0),'span_start':m.start(),'span_end':m.end(),
                            'current_value':str(actual),'current_minus_published':str(residual),'rounding_half_unit':str(tol),
                            'within_printed_rounding':abs(residual)<=tol,'original_ref':call['body_ref'],'current_cells':consumed}
                        article['values'].append(item); comparisons.append(item)
                        if not accumulated and currency == 'USD':
                            rs = [r for r in regional['checks'] if r['table']==table and r['month']==call['month'] and r['national_row']==rownum]
                            assert len(rs) <= 1
                            if rs:
                                rr = rs[0];rv = Decimal(rr['regional_sum'])-Decimal(value); rt = tol+Decimal(rr['tolerance'])
                                region_comparisons.append({'month':call['month'],'table':table,'source_row':rownum,'printed':value,
                                    'regional_sum':rr['regional_sum'],'regional_minus_published':str(rv),'tolerance':str(rt),
                                    'within_printed_rounding':abs(rv)<=rt,'original_release_ref':call['body_ref'],'source152_check':rr})
        articles.append(article)
    assert sorted(a['month'] for a in articles) == MONTHS
    for a in articles:
        for v in a['values']:
            if not v['accumulated']:continue
            prior = [x for p in articles if p['month'][:4] == a['month'][:4] and p['month'] <= a['month'] for x in p['values']
                if not x['accumulated'] and x['table']==v['table'] and x['currency']==v['currency'] and x['source_row']==v['source_row']]
            total = sum(Decimal(x['printed_value']) for x in prior); residual = total-Decimal(v['printed_value'])
            tol = Decimal(v['rounding_half_unit'])+sum(Decimal(x['rounding_half_unit']) for x in prior)
            cumulative_comparisons.append({'month':a['month'],'table':v['table'],'currency':v['currency'],'source_row':v['source_row'],
                'original_months':len(prior),'sum_original_monthly':str(total),'original_cumulative':v['printed_value'],
                'residual':str(residual),'tolerance':str(tol),'within_combined_rounding':abs(residual)<=tol})
    write_json(OUT/'monthly-release-inventory.json',{'articles':articles,'uncollected_years':[2022,2023,2024,2025],
        'first_vintage_certified':False,'full_historical_input_admitted':False,'code_ref':ref(__file__)})
    write_json(OUT/'published-current-comparison.json',{'checks':comparisons,'differences':[x for x in comparisons if not x['within_printed_rounding']]})
    write_json(OUT/'original-accounting.json',{'checks':accounting,'failures':[x for x in accounting if not x['passed']]})
    write_json(OUT/'regional-published-comparison.json',{'checks':region_comparisons,'differences':[x for x in region_comparisons if not x['within_printed_rounding']],
        'source152_scope_gaps':regional['scope_gaps'],'cause_certified':False})
    write_json(OUT/'original-cumulative-comparison.json',{'checks':cumulative_comparisons,'differences':[x for x in cumulative_comparisons if not x['within_combined_rounding']]})
    summary = {'articles':len(articles),'national':sum(a['source_scope']=='national' for a in articles),'official_branch':sum(a['source_scope']!='national' for a in articles),
        'requests':len(calls),'GETs':len(gets),'received_bytes':sum(c['byte_size'] for c in gets),'monthly_values':sum(not x['accumulated'] for x in comparisons),
        'cumulative_values':sum(x['accumulated'] for x in comparisons),'current_differences':dict(Counter(('cumulative' if x['accumulated'] else 'monthly')+':'+x['table']+':'+x['currency'] for x in comparisons if not x['within_printed_rounding'])),
        'original_accounting_checks':len(accounting),'original_accounting_failures':sum(not x['passed'] for x in accounting),
        'regional_checks':len(region_comparisons),'regional_differences':sum(not x['within_printed_rounding'] for x in region_comparisons),
        'cumulative_checks':len(cumulative_comparisons),'cumulative_differences':sum(not x['within_combined_rounding'] for x in cumulative_comparisons),
        'clocks':[{'month':a['month'],'release':a['release_time_field'],'display':a['display_publication_date'],'source_scope':a['source_scope'],
                   'http_last_modified':a['http_last_modified']} for a in articles],
        'monthly_first_vintage_certified':0,'domestic_nonresident_definition_articles':sum(a['domestic_nonresident_receipts_included_in_definition'] for a in articles)}
    write_json(OUT/'inspection-summary.json',summary);shutil.copyfile(__file__,OUT/Path(__file__).name)
    print(json.dumps(summary,ensure_ascii=False))


if __name__ == '__main__':inspect()
