"""Read inherited registered issuer originals and immutable current books only."""
from common import *
from paths import result_path,account_cache
from quant_research.adapters.storage import read_json,write_json,file_hash
from quant_research.continuity.session import reference
import argparse,pandas as pd
import sys
PDF_RUNTIME=Path('C:/Users/zijunliu/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/Lib/site-packages')
sys.path.append(str(PDF_RUNTIME))
import pypdf
assert Path(pypdf.__file__).resolve().is_relative_to(PDF_RUNTIME.resolve())
from pypdf import PdfReader

def main(item):
    l=ledger();prior=ROOT/'reports/research-4d4f36dbb67c48f2b42c3bfbf5176a46/receipts/issuer-originals-archive.json';idx=read_json(prior);orig=[]
    for row in idx['originals']:
        obj=row['object'];raw=l.store.resolve(obj['sha256']);assert file_hash(raw)==obj['sha256']
        dest=OUT/'company-action-originals'/(obj['sha256']+'.pdf');dest.parent.mkdir(parents=True,exist_ok=True)
        if not dest.exists():dest.write_bytes(raw.read_bytes())
        txt='\n'.join(p.extract_text() or '' for p in PdfReader(dest).pages)
        out=dest.with_suffix('.txt')
        if not out.exists():out.write_text(txt,encoding='utf-8')
        orig.append({'pdf_ref':reference(dest),'text_ref':reference(out),'prior_registered_object':obj})
    r=read_json(result_path(item));rows={}
    for role,ref in {**r['accounts'],**r['base_accounts']}.items():
        t,_=account_cache(item).load_account(ref['account_id'],ref['identity'],required=True);po=t['positions'];z=po[po.position_after.gt(0)&po.market_value.eq(0)];o=t['orders'];ca=t['corporate_actions']
        entries={}
        for code in sorted(z.ts_code.unique()):
            pc=po[po.ts_code.eq(code)];zc=z[z.ts_code.eq(code)]
            oc=o[o.ts_code.eq(code)]
            prior_position=pc[pc.trade_date.lt(zc.trade_date.min())&pc.position_after.gt(0)].sort_values('trade_date').tail(1)
            cache_dir=OUT/'campaign'/item/'_accounts/accounts'/ref['account_id']
            entries[code]={'zero_code_session_rows':len(zc),'zero_distinct_sessions':int(zc.trade_date.nunique()),'first_zero_date':str(zc.trade_date.min()),'last_zero_date':str(zc.trade_date.max()),'quantities':sorted(map(float,zc.position_after.unique())),'net_contribution_cny':float(pc.pnl_contribution_cny.sum()),'first_positive_position':str(pc.loc[pc.position_after.gt(0),'trade_date'].min()),'first_actual_buy_order':oc[oc.fill_quantity.gt(0)].sort_values('trade_date').head(1).to_dict('records'),'last_positive_valuation_before_zero':prior_position.to_dict('records'),'first_zero_loss_cny':float(zc.iloc[0].pnl_contribution_cny),'rights_date_positions':{day:pc.loc[pc.trade_date.eq(pd.Timestamp(day)),['position_before','position_after','valuation_price','market_value']].to_dict('records')for day in ('2022-10-26','2023-02-07')},'native_orders':oc.to_dict('records'),'native_actions':ca[ca.ts_code.eq(code)].to_dict('records') if len(ca) and 'ts_code' in ca else [],'original_book_refs':{name:reference(cache_dir/(name+'.parquet'))for name in ('positions','orders','corporate_actions')}}
        if entries:rows[role]={'account_id':ref['account_id'],'zero_code_session_rows':len(z),'distinct_zero_sessions':int(z.trade_date.nunique()),'by_code':entries}
    notes={'002013.SZ':'Issuer2023-020正文2023-02-07；cash option要求2022-10-26有效反对及连续持有，不能假定本原账户符合；否则换股，真实后继分配及日期缺。2023-03-02原件为终止上市申请受理，非最终决定；零估值不证明合法损失100%。','601028.SH':'Issuer2025-031自愿退市，record2025-04-16，4/17..23主动申报13.20现金选择权；不是自动结算或换股。2025-038公开合计申报/资金非本账户行权记录，本账户实际权利现金映射缺。'}
    write_json(OUT/'analysis'/item/'company-action-note-v2.json',{'item':item,'source_receipt_ref':reference(prior),'originals':orig,'issuer_facts_body_dates':notes,'affected_native_roles':rows,'result_ref':reference(result_path(item)),'previous_diagnostic_ref':reference(OUT/'analysis'/item/'company-action-note.json'),'pdf_reader':{'module':pypdf.__file__,'runtime':'Explicit bundled pure-Python PDF dependency; researchinterpreter/PYTHONPATH unchanged'},'scope':'Read-only attribution; account unchanged. No addback,delete,exercise or replay. Quantity-positive zero marks consume native14slots. Book valuation carried to March16 does not turn it into a market trade quote. Cash option eligibility requires effective dissent, continuous eligible holdings and successful application; record holdings alone do not suffice; later purchases do not enlarge dissent rights. Issuer2023-031 is application acceptance, not final termination decision; conversion allocation/date and subsequent dividends absent in frozen account.'})
    print(item,'companyaction rights mapping limits', {r:{code:{k:v for k,v in z.items()if k not in ('native_orders','native_actions')}for code,z in row['by_code'].items()}for r,row in rows.items()},flush=True)
    print('Issuer original text paths',[(z['pdf_ref']['sha256'],z['text_ref']['path'])for z in orig],flush=True)
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('item');main(p.parse_args().item)
