"""Version3: preserve annual units,transition growth and anchored combined-period context."""
from collections import Counter
from decimal import Decimal
import calendar,re

PRODUCTS={'raw_coal':r'(?:生产原煤|原煤产量)', 'crude_oil':r'(?:生产原油|原油产量)',
 'crude_refined':r'(?:加工原油|原油加工量)', 'natural_gas':r'(?:生产天然气|天然气产量)', 'electricity':r'(?:发电量|发电)'}
UNITS={'raw_coal':['亿吨','万吨'],'crude_oil':['万吨','亿吨'],'crude_refined':['万吨','亿吨'],'natural_gas':['亿立方米'],'electricity':['亿千瓦时','万亿千瓦时']}
POWER=['火电','水电','核电','风电','太阳能发电']
NUMBER=r'\d+(?:\.\d+)?'
PERIOD=re.compile(r'(?:(?P<start>\d{1,2})[—–－\-至～~](?P<end>\d{1,2})月(?:份)?|(?P<half>上半年)|(?P<single>\d{1,2})月(?:份)?)')
GROWTH=re.compile(r'(?:(?:同比(?:增速由上月(?:增长|下降)'+NUMBER+r'%转为)?|比上年)(?:(?P<direction>增长|下降)(?P<number>'+NUMBER+r')%|(?P<flat>持平))|(?P<flat2>与上年同期持平))')
DAILY=re.compile(r'(?:日均(?:产量|加工量|加工原油|加工|发电量|发电)|日产)(?:首次突破'+NUMBER+r'亿千瓦时，达)?(?P<amount>'+NUMBER+r')(?P<unit>万吨|亿立方米|亿千瓦时)')
FACTOR={'亿吨':Decimal(10)**8,'万吨':Decimal(10)**4,'亿立方米':Decimal(10)**8,'亿千瓦时':Decimal(10)**8,'万亿千瓦时':Decimal(10)**12}

def normalize(text):return re.sub(r'\s+','',text)

def period_before(text,offset):
    # A reporting clause ends its period label with a comma. Comparison-month
    # phrases such as 比5月份 and 5月份为增长 are not reporting-period changes.
    pattern=re.compile(r'(?:^|[。，；])(?P<label>(?:20\d{2}年)?(?:\d{1,2}[—–－\-至～~]\d{1,2}月(?:份)?|\d{1,2}月(?:份)?|上半年|全年|一季度|前三季度|1[—–－\-]3季度)|20\d{2}年)(?=[，,]|火电)')
    matches=list(pattern.finditer(text,0,offset))
    if not matches:return None
    m=matches[-1];label=m['label'];clean=re.sub(r'^20\d{2}年','',label)
    if clean=='上半年':a,b=1,6
    elif clean in ['一季度']:a,b=1,3
    elif clean in ['前三季度','1—3季度','1-3季度']:a,b=1,9
    elif clean=='全年' or not clean:a,b=1,12
    else:
        nums=list(map(int,re.findall(r'\d+',clean)));a,b=(nums[0],nums[-1])
    return {'months':[a,b],'literal':label,'normalized_span':[m.start('label'),m.end('label')]} if 1<=a<=b<=12 else None

def value(match):
    if match['flat'] or match['flat2']:return '0'
    return ('-' if match['direction']=='下降' else '')+match['number']

def interval(number,unit):
    n=Decimal(number);radius=Decimal(10)**n.as_tuple().exponent/2
    return [(n-radius)*FACTOR[unit],(n+radius)*FACTOR[unit]]

def extract(parsed,period):
    year,month=map(int,period.split('-'));current=[1,2] if month==2 else [month,month];ytd=[1,month]
    unique={}
    for p in parsed['source_paragraphs']:unique.setdefault(p['text'],[]).append(p['index'])
    quantities=[];powers=[]
    for text,indices in unique.items():
        normalized=normalize(text);matches=[]
        for field,prefix in PRODUCTS.items():
            pattern=prefix+r'(?P<amount>'+NUMBER+r')(?P<unit>'+'|'.join(UNITS[field])+')'
            matches.extend((m,field) for m in re.finditer(pattern,normalized) if normalized[max(0,m.start()-2):m.start()] not in ['日均','日产'])
        matches.sort(key=lambda pair:pair[0].start())
        for i,(m,field) in enumerate(matches):
            limit=matches[i+1][0].start() if i+1<len(matches) else len(normalized)
            sentence_end=normalized.find('。',m.end())
            if sentence_end!=-1:limit=min(limit,sentence_end)
            segment=normalized[m.end():limit];growth=GROWTH.search(segment);daily=DAILY.search(segment);scope=period_before(normalized,m.start());growth_basis='explicit_yoy'
            if growth is None and field=='crude_refined':
                implicit=re.match(r'[，,](?P<direction>增长|下降)(?P<number>'+NUMBER+r')%',segment)
                if implicit and any(k in normalized[:m.start()] for k in ['同比','比上年']):growth=implicit;growth_basis='coordinated_yoy_continuation_requires_semantic_review'
            quantities.append({'field':field,'amount':m['amount'],'unit':m['unit'],'scope':scope,'reported_yoy_percent':(('-' if growth['direction']=='下降' else '')+growth['number'] if growth_basis!='explicit_yoy' else value(growth)) if growth else None,'growth_basis':growth_basis,
             'growth_literal':growth[0] if growth else None,'daily_amount':daily['amount'] if daily else None,'daily_unit':daily['unit'] if daily else None,'daily_literal':daily[0] if daily else None,
             'source_paragraph':text,'all_equal_paragraph_indices':indices,'normalized_quantity_literal':m[0],'normalized_quantity_span':[m.start(),m.end()],'normalized_tail':segment})
        for kind in POWER:
            pattern=re.escape(kind)+r'(?:发电量)?(?:同比)?(?:(?P<direction>增长|下降)(?P<number>'+NUMBER+r')%|(?P<flat>持平))'
            for m in re.finditer(pattern,normalized):
                scope=period_before(normalized,m.start())
                if scope is None and month==2:
                    context=[q for q in quantities if q['field']=='electricity' and q['scope'] and q['scope']['months']==[1,2] and q['source_paragraph']!=text]
                    if len(context)==1:
                        scope={'months':[1,2],'literal':context[0]['scope']['literal'],'normalized_span':None,'inherited_from_explicit_electricity_paragraph':context[0]['source_paragraph'],'context_paragraph_indices':context[0]['all_equal_paragraph_indices']}
                powers.append({'type':kind,'reported_yoy_percent':'0' if m['flat'] else ('-' if m['direction']=='下降' else '')+m['number'],'scope':scope,
                 'source_paragraph':text,'all_equal_paragraph_indices':indices,'normalized_literal':m[0],'normalized_span':[m.start(),m.end()]})
    def selected(records,key,expected,months):
        matches=[r for r in records if r[key]==expected and r['scope'] and r['scope']['months']==months]
        return {'status':'explicit_unique' if len(matches)==1 else 'absent_or_unparsed' if not matches else 'ambiguous_multiple','matches':matches}
    current_rows=[];ytd_rows=[];power_rows=[];days=sum(calendar.monthrange(year,m)[1] for m in range(current[0],current[1]+1))
    for field in PRODUCTS:
        item={'field':field,**selected(quantities,'field',field,current),'printed_precision_check':None}
        if item['status']=='explicit_unique':
            q=item['matches'][0]
            if q['daily_amount'] is not None:
                a=interval(q['amount'],q['unit']);d=[v*days for v in interval(q['daily_amount'],q['daily_unit'])]
                item['printed_precision_check']={'period_days':days,'quantity_interval':[str(v) for v in a],'daily_times_days_interval':[str(v) for v in d],
                 'overlap':max(a[0],d[0])<min(a[1],d[1]),'claim':'Compatibility of printed precision only; no reconstructed unrounded quantity.'}
        current_rows.append(item)
        if month!=2:ytd_rows.append({'field':field,**selected(quantities,'field',field,ytd)})
    for kind in POWER:power_rows.append({'type':kind,**selected(powers,'type',kind,current)})
    return {'period':period,'current_months':current,'combined_January_February':month==2,'period_days':days,'current_products':current_rows,'separate_ytd_products':ytd_rows,'current_power_growth':power_rows,
     'all_explicit_quantities':quantities,'all_explicit_power_growth':powers,'unique_source_paragraphs':len(unique),'core_numeric_complete':all(r['status']=='explicit_unique' and r['matches'][0]['reported_yoy_percent'] is not None for r in current_rows),
     'numeric_semantics_verified':False,'daily_input_ready':False,'first_vintage_qualified':False,'candidate_designed':False}

def summarize(records):
    c=Counter();gaps=[]
    for r in records:
        c['periods']+=1;c['core_complete_periods']+=r['core_numeric_complete'];c['combined_periods']+=r['combined_January_February']
        for category in ['current_products','separate_ytd_products','current_power_growth']:
            for item in r[category]:
                c[category+'_expected']+=1
                if item['status']!='explicit_unique':gaps.append({'period':r['period'],'category':category,'field':item.get('field',item.get('type')),'status':item['status']});continue
                q=item['matches'][0];c[category+'_unique']+=1;c['numeric_readings']+=int('amount' in q)+int(q['reported_yoy_percent'] is not None)
                if q['reported_yoy_percent'] is None:gaps.append({'period':r['period'],'category':category,'field':q.get('field',q.get('type')),'status':'growth_absent_or_unparsed'})
                if category=='current_products':
                    if q['daily_amount'] is None:gaps.append({'period':r['period'],'category':'daily_mean','field':q['field'],'status':'absent_or_unparsed'})
                    else:
                        c['daily_means']+=1;c['numeric_readings']+=1;c['precision_checks']+=1;c['precision_passes']+=item['printed_precision_check']['overlap']
    return {'metrics':dict(c),'gaps':gaps,'source_ready_for_development':False,'daily_input_ready':False,'candidate_designed':False}
