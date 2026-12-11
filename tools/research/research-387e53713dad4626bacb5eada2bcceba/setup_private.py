from common import *
import re,py_compile,json
p=CODE/'provider.py';s=p.read_text(encoding='utf-8-sig');s=s.replace("vx=train[FUT]-train[FUT].mean();den=float(vx@vx)","xv=train[FUT].to_numpy(float);yv=train[PROD].to_numpy(float);den=float(np.sum((xv-xv.mean())**2))").replace("beta=float(vx@(train[PROD]-train[PROD].mean())/den);alpha=float(train[PROD].mean()-beta*train[FUT].mean())","beta=float(np.sum((xv-xv.mean())*(yv-yv.mean()))/den);alpha=float(yv.mean()-beta*xv.mean())")
p.write_text(s,encoding='utf8',newline='\n')
# Adapt inherited audit only to this run's exact roles and adapter merged quote source.
s=(ROOT/'tools/research/research-41c5baf08bbc46178e128f78a08d5189/mechanism_audit-v3.py').read_text(encoding='utf8')
s=s.replace("opening=P.quote_panels(pd.read_parquet(read_json(ART/'source-audit.json')['quote_ref']['path']))['open']","opening=pd.read_parquet(ART/'actual-merged-open-quotes.parquet')")
s=s.replace("dynamic=D['kind'] in P.FOCUS and (role=='information' or D['kind']==P.KINDS[4] and role=='matched')","dynamic=role in ({P.KINDS[0]:('information','matched','midpoint'),P.KINDS[1]:('information','matched'),P.KINDS[2]:('information','reverse'),P.KINDS[3]:('information','matched'),P.KINDS[4]:('information','matched','trend')}[D['kind']])")
s=s.replace("'quote_ref':read_json(ART/'source-audit.json')['quote_ref']","'quote_ref':ref(ART/'actual-merged-open-quotes.parquet')")
s=s.replace("'reason':reason})","'reason':reason,'original_last3_actual_fill_dates':[str(z.date()) for z in sorted(pd.DatetimeIndex(o.loc[o.trade_date.lt(day)&o.ts_code.eq(c)&o.filled_shares.ne(0),'trade_date'].unique()))[-3:]]})")
(CODE/'mechanism_audit.py').write_text(s,encoding='utf8',newline='\n')
# Private role mapping is frozen before any account; dynamic midpoint is not static.
P=provider();mapping={'roles':P.ROLES,'source_codes':P.SOURCE_CODES,'focus':P.FOCUS,'required':P.REQUIRED,'static':{P.KINDS[0]:['fixed_cn','ten'],P.KINDS[1]:['gold','ten'],P.KINDS[2]:['matched','bank','property','ten'],P.KINDS[3]:['fixed','future','producer','ten'],P.KINDS[4]:['fixed','cn','gold','ten']},'dynamic_refresh':{P.KINDS[0]:['information','matched','midpoint'],P.KINDS[1]:['information','matched','fixed'],P.KINDS[2]:['information','reverse'],P.KINDS[3]:['information','matched'],P.KINDS[4]:['information','matched','trend']},'representative':'A196-02 historical diagnostic; excluded from formal comparison roles','original_qualification':'original four Base/matched normal&cost gates; extra controls explain opportunity cost, no new gate','frame_identity':'receipt metadata uses scalar/stable JSON strings; initialized empty selection legal'}
write_json(ART/'private-role-map.json',mapping)
for p in [CODE/'provider.py',CODE/'mechanism_audit.py',CODE/'runner.py',CODE/'review.py']:
 t=p.read_text(encoding='utf-8-sig');assert not re.search(r'[\x00-\x08\x0b\x0c\x0e-\x1f]',t);py_compile.compile(str(p),cfile=str(ART/(p.stem+'.syntax.pyc')),doraise=True)
print(json.dumps({'private_map':ref(ART/'private-role-map.json'),'control_char_scan':'passed','py_compile':'passed','accounts_run':0}))
