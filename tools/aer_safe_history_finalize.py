"""Freeze the directly published common-field scope before actual Base input replay."""
from pathlib import Path
import json
import shutil

from aer_safe_history_source import OUT, PREP, MONTHS, ref
from quant_research.adapters.storage import read_json, write_json, file_hash


def finalize():
    assert not (OUT/'review.json').exists()
    inventory=read_json(OUT/'full-monthly-inventory.json');a=inventory['articles'];summary=read_json(OUT/'inspection-summary.json')
    assert [r['month'] for r in a]==MONTHS and not inventory['acquisition_gaps'] and not inventory['field_gaps']
    assert summary['new_originals']==52 and summary['restored_national']==15 and summary['independently_verified_values']==1160
    assert summary['monthly_values']==608 and summary['cumulative_values']==552 and summary['original_accounting_failures']==0
    assert summary['original_accounting_checks']==136 and summary['cumulative_differences']==40
    differences=read_json(OUT/'published-current-comparison.json')['differences']
    assert len(differences)==84 and sum(not v['accumulated'] for v in differences)==34 and all(v['table']=='conversion' for v in differences)
    assert all(r['release_time_field']<s['release_time_field'] for r,s in zip(a,a[1:]))
    assert all(r['release_date_equals_display'] and r['domestic_nonresident_receipts_included_in_definition'] for r in a)
    assert len(summary['clock_path_disagreements'])==3 and not summary['clock_display_disagreements']
    panel=[]
    for article in a:
        values={}
        for v in article['values']:
            if v['accumulated'] or (v['table']=='conversion' and v['source_row'] not in [5,15]) or (v['table']=='cross_border' and v['source_row'] not in [5,23]):continue
            key=v['table']+'_'+v['currency']+'_'+('receipts' if v['source_row']==5 else 'payments')
            values[key]={'printed_value':v['printed_value'],'unit':v['unit'],'original_ref':v['original_ref'],'original_span':v['matched_span']}
        assert len(values)==8
        panel.append({'month':article['month'],'reported_publication_time':article['release_time_field'],'display_publication_date':article['display_publication_date'],
            'url_path_date':article['url_path_date'],'url':article['url'],'original_ref':article['original_ref'],'fields':values,
            'available_at':None,'first_vintage_certified':False})
    assert len({tuple(sorted(r['fields'])) for r in panel})==1
    source_contract={'records':panel,'record_count':67,'direct_common_fields':8,'printed_common_values':536,
        'date_policy':'Retain the original page publication field only; do not admit a daily available_at clock until the next explicit complete Base/source contract validation.',
        'meaning':'conversion receipts/payments denote bank settlement/sale (bank own and client combined). cross_border is the legacy key for bank-client nonresident receipts/payments, including specified domestic transactions and both RMB and foreign currency; it is not pure cross-border capital flow.',
        'limits':['2022-07 onward does not print the earlier net fields; no missing printed net filled here.',
                  'No bank-own/client or transaction-project breakdown is admitted from these total fields.',
                  'First visible and no-revision claims remain uncertified. Current monthly and original cumulative differences are retained.',
                  'All44 actual Base dependencies must be restored and prepared; full daily input qualification is not this source inventory.'],
        'candidate_designed':False,'source_ready_for_new_design':False,'code_ref':ref(__file__)}
    write_json(OUT/'common-field-inventory.json',source_contract)
    old=read_json(OUT/'inputs/source153/review.json')
    result={'status':'full_monthly_originals_verified_actual_base_input_pending','candidate_designed':False,'source_ready_for_new_design':False,
        'new_accounts':0,'candidate_full_return':None,'deployment_qualified':False,'requests':77,'successful_responses':76,'catalog_transport_failures':1,
        'new_originals':52,'restored_national_originals':15,'national_originals':67,'months':MONTHS,'received_bytes':summary['received_bytes'],
        'monthly_values':608,'cumulative_values':552,'independently_verified_values':1160,'common_direct_fields':8,'common_values':536,
        'published_current_monthly_differences':34,'published_current_cumulative_differences':50,'original_cumulative_differences':40,
        'accounting_checks':136,'accounting_failures':0,'first_vintage_certified':False,'url_date_disagreements':3,
        'observed':'All 67 main-site monthly originals are present; 52 new originals and 15 restored originals. 1160 printed values independently read, 536 common monthly total fields bound to originals. Four branch versions agree on 84 fields and retain their later/own clocks.',
        'explanation':'Original-report coverage is complete for January2021-July2026, while actual Base daily input preparation remains undone. Three URL dates disagree with page publication dates, but displayed dates and RELEASETIME agree. Conversion totals differ from current history in 34 monthly and 50 cumulative values; original monthly sums differ from later cumulative releases in 40 checks. These versions cannot be silently mixed.',
        'memory_application':read_json(PREP/'preflight.json')['memory_application'],
        'failure_boundary':old['failure_boundary']+' The first catalog selection, skipped 及全年 title, overlooked restored December2025 link and page24 URLError remain archived. Supplemental routing did not retry or refund that request. Source152 detailed/regional/first-vintage limits are not removed by common-total coverage.',
        'next_action':'Use the archived 67 national originals and 536 common monthly total values; no repeat catalog/original acquisition. Before any A214 design, freeze an explicit page-publication/retained-version policy and missing/staleness rules for the common fields, restore all565 actual market members for full44 Base carriers, run the real provider prepare and verify every actual day input/target/mask against its frozen identity. Keep a separate conservative version-clock view and all original/current/cumulative differences; 2026 June and July reports are after the July16 Base cutoff. Longer pre2021 history or bank/client/project breakdown must be separately complete if required later. Preserve A203 and all scientific/future-confirmation constraints. Budget revision uses an explicit same-mechanism administrative reopening, not a duplicate revise.',
        'reopen_condition':'Complete actual Base market preparation plus a frozen, verified daily source clock/version contract using these originals; further source scope only if explicitly required and fully verified before economic design.'}
    write_json(OUT/'review.json',result);shutil.copyfile(__file__,OUT/Path(__file__).name)
    print(json.dumps({'status':result['status'],'common_values':536,'originals':67,'source_ready_for_new_design':False},ensure_ascii=False))


if __name__=='__main__':finalize()
