"""Independent visible-text and arithmetic readback before source153 closeout."""
from decimal import Decimal
from html.parser import HTMLParser
from pathlib import Path
import json
import re
import shutil

from aer_safe_monthly_source import ROOT, OUT, PREP, MONTHS, ref
from aer_safe_monthly_recovery import RECOVERY
from quant_research.adapters.storage import read_json, write_json, file_hash


class Visible(HTMLParser):
    def __init__(self):super().__init__();self.hidden=0;self.parts=[]
    def handle_starttag(self,tag,attrs):
        if tag in ['script','style']:self.hidden+=1
    def handle_endtag(self,tag):
        if tag in ['script','style']:self.hidden-=1
    def handle_data(self,data):
        if not self.hidden:self.parts.append(data)


def verify():
    assert not (OUT/'independent-readback.json').exists()
    inventory = read_json(OUT/'monthly-release-inventory.json'); summary = read_json(OUT/'inspection-summary.json')
    verified=0; monthly=0; cumulative=0
    for article in inventory['articles']:
        original=Path(article['original_ref']['path']);assert file_hash(original)==article['original_ref']['sha256']
        raw=original.read_bytes().decode('utf-8'); reader=Visible();reader.feed(raw)
        text=re.sub(r'\s+','', ''.join(reader.parts));assert article['title'] in text and article['body'] in text
        assert article['display_publication_date'] in text and article['release_time_field'] in raw
        for value in article['values']:
            span=value['matched_span'];assert span in text and span==article['body'][value['span_start']:value['span_end']]
            labels = {'conversion':{5:'结汇',15:'售汇',25:'结售汇(?:顺差|逆差)'},
                      'cross_border':{5:'涉外收入',23:'对外付款',41:'涉外收付款(?:顺差|逆差)'}}
            pattern=labels[value['table']][value['source_row']]+r'([0-9]+(?:\.[0-9]+)?)'+value['unit']
            found=re.findall(pattern,span);assert len(found)==1
            signed=('-' if value['source_row'] in [25,41] and '逆差' in span else '')+found[0]
            assert signed==value['printed_value']
            total=sum(Decimal(str(c['field']['value'])) for c in value['current_cells'])
            assert total==Decimal(value['current_value']) and total-Decimal(signed)==Decimal(value['current_minus_published'])
            assert value['within_printed_rounding']==(abs(total-Decimal(signed))<=Decimal(value['rounding_half_unit']))
            verified+=1;monthly+=int(not value['accumulated']);cumulative+=int(value['accumulated'])
    assert verified==380 and monthly==200 and cumulative==180
    for name,residual,tolerance,passed in [('original-accounting.json','residual','tolerance','passed'),
        ('regional-published-comparison.json','regional_minus_published','tolerance','within_printed_rounding'),
        ('original-cumulative-comparison.json','residual','tolerance','within_combined_rounding')]:
        for r in read_json(OUT/name)['checks']:assert r[passed]==(abs(Decimal(r[residual]))<=Decimal(r[tolerance]))
    differences=read_json(OUT/'published-current-comparison.json')['differences']
    assert len(differences)==67 and all(r['table']=='conversion' for r in differences)
    assert sum(not r['accumulated'] for r in differences)==26
    assert summary['original_accounting_failures']==0 and summary['regional_differences']==2 and summary['cumulative_differences']==18
    for folder,name in [(PREP,'preparation'),(RECOVERY,'start-recovery')]:shutil.copytree(folder,OUT/'provenance'/name)
    proof={'originals':19,'source_values_verified':verified,'monthly_values':monthly,'cumulative_values':cumulative,
        'independent_parser':'stdlib HTMLParser suppressing scripts/styles, field-label extraction from original UTF-8 bytes',
        'code_ref':ref(__file__),'all_originals_preserved':True,'current_differences':67,'new_accounts':0}
    write_json(OUT/'independent-readback.json',proof);shutil.copyfile(__file__,OUT/Path(__file__).name)
    result={'status':'original_monthly_subset_verified_full_input_unqualified','candidate_designed':False,
        'source_ready_for_new_design':False,'new_accounts':0,'candidate_full_return':None,'deployment_qualified':False,
        'requests':43,'original_monthly_pages':19,'national_pages':15,'branch_republications':4,'catalogs':5,'received_bytes':599642,
        'monthly_values':200,'cumulative_values':180,'published_current_monthly_differences':26,'published_current_cumulative_differences':41,
        'original_accounting_checks':92,'original_accounting_failures':0,'regional_core_checks':54,'regional_core_differences':2,
        'original_monthly_to_cumulative_checks':180,'original_monthly_to_cumulative_differences':18,
        'monthly_first_vintage_certified':0,'months':MONTHS,
        'observed':'All 19 monthly release pages and five actual catalogs captured; 380 original printed values independently verified. Current conversion series differs in 26 monthly and 41 cumulative values; cross-border-labelled receipts/payments core totals fit printed rounding.',
        'explanation':'Original page clocks replace the all-series wrapper assumption for these pages only. Four 2021 pages are branch republications, including June published August 25. June2026 release is July17 after Base end July16; latest retained national monthly report before cutoff is May2026 on June15. 2022-2025 monthly originals and full Base preparation remain absent in this scope.',
        'memory_application':read_json(PREP/'preflight.json')['memory_application'],
        'failure_boundary':'Do not backdate current-series or cumulative changes, infer missing printed net values, equate nonresident receipts with capital inflows, or treat 19 pages as full history/first-vintage certification. All source152 differences, A203 power failures, accounting/exposure/future confirmation and deployment limits remain.',
        'next_action':'Continue bounded source-only acquisition of all 2022-2025 monthly original releases and locate national originals for the four 2021 branch months using observed catalog routes, including index42 from retained index41. Reuse these 24 successful URLs and their original printed values; do not refetch unchanged pages. Preserve 2021 conversion-version/cumulative conflicts and June regional discrepancy, plus the actual domestic nonresident receipt/payment definition. Reconcile required fields and original page clocks over the complete intended history, then restore/prepare all44actual Base carriers before any A214 economic design. A new budget revision invalidates active directions, so use an explicit same-mechanism administrative reopening with prior evidence, never duplicate revise or reset research counts.',
        'reopen_condition':'Bounded further original-monthly acquisition under preserved global budget, then complete fields/version/clocks and full actual Base dependency validation; no candidate designed or qualified replacement yet.'}
    write_json(OUT/'review.json',result)
    print(json.dumps({'verification':proof,'status':result['status']},ensure_ascii=False))


if __name__=='__main__':verify()
