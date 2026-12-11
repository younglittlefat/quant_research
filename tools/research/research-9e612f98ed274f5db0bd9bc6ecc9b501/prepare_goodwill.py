"""Parse actual provider rows and join annual balances without targets."""
from common import *
import json
from urllib.request import urlopen
from html.parser import HTMLParser
import numpy as np,pandas as pd
from quant_research.adapters.storage import write_json,read_json
from quant_research.continuity.session import reference
doc=OUT/'documentation/balance36.html';doc.parent.mkdir(parents=True,exist_ok=True)
if not doc.exists():
    with urlopen('https://tushare.pro/document/2?doc_id=36',timeout=30)as h:doc.write_bytes(h.read())
class Rows(HTMLParser):
    def __init__(self):super().__init__();self.rows=[];self.row=[];self.cell=None
    def handle_starttag(self,tag,attrs):
        if tag=='tr':self.row=[]
        if tag in ('td','th'):self.cell=[]
    def handle_data(self,data):
        if self.cell is not None:self.cell.append(data)
    def handle_endtag(self,tag):
        if tag in ('td','th')and self.cell is not None:self.row.append(''.join(self.cell).strip());self.cell=None
        if tag=='tr'and self.row:self.rows.append(self.row)
parser=Rows();parser.feed(doc.read_text(encoding='utf-8'))
exact=[r for r in parser.rows if r[0]in ['goodwill','intan_assets','total_assets','comp_type','report_type','ann_date','f_ann_date','update_flag']]
frames=[]
m=read_json(OUT/'provider-goodwill-manifest-v2.json')
assert not m['errors']
for page in m['pages']:
    z=json.loads(Path(page['path']).read_bytes())['data'];frames.append(pd.DataFrame(z['items'],columns=z['fields']))
x=pd.concat(frames,ignore_index=True).drop_duplicates()
for c in ['ann_date','f_ann_date','end_date']:x[c]=pd.to_datetime(x[c],format='%Y%m%d',errors='coerce')
for c in ['total_assets','goodwill','intan_assets','report_type','comp_type','update_flag']:x[c]=pd.to_numeric(x[c],errors='coerce')
x['visible']=x[['ann_date','f_ann_date']].max(axis=1)
# Actual existing market calendar maps release strictly to the next session.
from quant_research.lanes.adapters import Context
from quant_research.lanes.fire_complements import FIRERound6
a=FIRERound6(Context(SNAPSHOTS,initial_cash=1e6));cal=a.market.calendar
x['available']=x.visible.map(lambda d:cal[cal.searchsorted(d,side='right')]if pd.notna(d)and cal.searchsorted(d,side='right')<len(cal)else pd.NaT)
x.to_parquet(OUT/'goodwill78-annual.parquet',index=False)
f=pd.read_parquet(OUT/'source-frame-v4.parquet');out=[]
for day,g in f.groupby('formation_date',sort=True):
    y=x[x.visible.lt(day)&x.available.le(day)&x.report_type.eq(1)&x.comp_type.eq(1)].sort_values(['ts_code','end_date','visible','update_flag'],kind='mergesort').drop_duplicates(['ts_code','end_date'],keep='last')
    y=y.rename(columns={c:'balance78_'+c for c in y.columns if c not in ('ts_code','end_date')})
    out.append(g.merge(y,on=['ts_code','end_date'],how='left',validate='many_to_one'))
pd.concat(out,ignore_index=True).to_parquet(OUT/'source-frame-v5.parquet',index=False)
write_json(OUT/'goodwill-source-audit-v1.json',{'annual_rows':len(x),'company_years':int(x[['ts_code','end_date']].drop_duplicates().shape[0]),'field_counts':{c:{'missing':int(x[c].isna().sum()),'zero':int(x[c].eq(0).sum()),'positive':int(x[c].gt(0).sum()),'negative':int(x[c].lt(0).sum())}for c in ['goodwill','intan_assets','total_assets']},'doc_exact_rows':exact,'doc_ref':reference(doc),'manifest_ref':reference(OUT/'provider-goodwill-manifest-v2.json'),'annual_ref':reference(OUT/'goodwill78-annual.parquet'),'frame_ref':reference(OUT/'source-frame-v5.parquet'),'source':'balancesheet_vip annual reporttype1 industrialcomp_type1 same native fiscalend, performation latest visible maxann/fann strictlybeforeformation available nextactualsession; current20261003vendor revisions notcertifiedfirstPIT; CNY balances, goodwill notimpairmentexpense orcashpayment','targets_generated':False,'returns_observed':False})
print('goodwill parsed',len(x),'exactdoc',exact,flush=True)
