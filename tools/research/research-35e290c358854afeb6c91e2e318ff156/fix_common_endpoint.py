from common import *
p=CODE/'provider.py';s=p.read_text(encoding='utf8');s=s.replace("z=z.loc[ds];X=np.c_", "z=z.loc[ds];common_last=z.iloc[-1].copy();common_last['trade_date']=ds[-1]\n   if not fresh(common_last,date):return False,{}, {'source_reason':'shares_common_endpoint_age10'}\n   X=np.c_")
p.write_text(s,encoding='utf8',newline='\n')
