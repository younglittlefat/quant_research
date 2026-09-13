"""Bounded current-version inventory; no historical availability or strategy admission."""
from pathlib import Path
from decimal import Decimal
import json, re, shutil, hashlib

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT/'artifacts/aer-external-income-source-v1'
def read(p): return json.loads(p.read_text(encoding='utf-8'))
def write(p, v): p.write_text(json.dumps(v, ensure_ascii=False, indent=2), encoding='utf-8')

def main():
    assert not (OUT/'artifact_bundle.json').exists()
    decoded = read(OUT/'workbook-readback.json'); calls = read(OUT/'network-calls.json')['calls']
    inventory = []; checks = []; panels = []
    # Fixed stored-unit tolerance before executing any account identity checks.
    tolerance = Decimal('0.000001')
    for book in decoded['books']:
        assert hashlib.sha256((OUT/book['source']['file']).read_bytes()).hexdigest() == book['source']['sha256']
        bop = '004' in book['source']['file']
        for sheet in book['sheets']:
            cells = {(c['row'], c['column']): c for c in sheet['cells']}
            inventory.append({'file': book['source']['file'], 'sheet': sheet['name'], 'rows': sheet['rows'], 'columns': sheet['columns'], 'nonempty': len(cells), 'formulas': sum(c['type']=='f' for c in sheet['cells'])})
            if not sheet['name'].startswith('季度'): continue
            header = 4 if bop else 3
            periods = []
            for (r, col), c in cells.items():
                if r != header or col < 2: continue
                label = str(c['value']).strip()
                if bop:
                    match = re.fullmatch(r'(\d{4})Q([1-4])', label)
                    period = label if match else None
                else:
                    match = re.fullmatch(r'(\d{4})年(?:(3|6|9)月)?末', label)
                    period = f'{match[1]}Q{int(match[2])//3 if match[2] else 4}' if match else None
                if period: periods.append((period, col, label))
            rows = list(range(60,69)) if bop else [5,6,7,16,17,22,35,40,99,105,106,115,116,121,134,139]
            relations = [(60,[61,62],[1,1]),(63,[64,65],[1,1]),(66,[67,68],[1,1]),(60,[63,66],[1,1]),(61,[64,67],[1,1]),(62,[65,68],[1,1])] if bop else [(5,[6,105],[1,-1]),(6,[7,16,35,40,99],[1]*5),(105,[106,115,134,139],[1]*4),(16,[17,22],[1,1]),(115,[116,121],[1,1])]
            panel = {'file': book['source']['file'], 'sheet': sheet['name'], 'unit_row': [c for c in sheet['cells'] if c['row']==(3 if bop else 2)], 'periods': len(periods), 'first': periods[0][0], 'last': periods[-1][0], 'rows': {str(r): cells.get((r,1),{}).get('value') for r in rows}, 'values': [], 'missing': []}
            for period, col, label in periods:
                values = {str(r): cells.get((r,col),{}).get('value') for r in rows}
                panel['values'].append({'period':period,'column':col,'raw_header':label,'values':values})
                panel['missing'].extend({'period':period,'row':int(r)} for r,v in values.items() if not isinstance(v,(int,float)))
                for target, parts, signs in relations:
                    group = [values[str(r)] for r in [target]+parts]
                    if not all(isinstance(v,(int,float)) for v in group):
                        checks.append({'sheet':sheet['name'],'period':period,'row':target,'status':'missing_input'}); continue
                    delta = Decimal(str(group[0]))-sum((Decimal(str(v))*s for v,s in zip(group[1:],signs)), Decimal(0))
                    checks.append({'sheet':sheet['name'],'period':period,'row':target,'residual':str(delta),'status':'pass' if abs(delta)<=tolerance else 'difference'})
            panels.append(panel)
    write(OUT/'quarterly-panels.json', panels); write(OUT/'accounting-checks.json', {'tolerance_stored_units':str(tolerance),'checks':checks})
    clocks = []
    for i in [2,3]:
        html = (OUT/f'raw/{i:03}/decoded.html').read_text(encoding='utf-8')
        clocks.append({'url':calls[i]['url'],'release_meta':re.findall(r'<meta[^>]+RELEASETIME[^>]*>',html,re.I),'source_ref':calls[i]['body_ref'],'available_at_for_historical_quarters':None})
    summary = {'sheets':inventory,'panels':[{k:v for k,v in p.items() if k not in ['values','unit_row']} for p in panels], 'accounting_status':{s:sum(c['status']==s for c in checks) for s in ['pass','difference','missing_input']}, 'clocks':clocks, 'raw_bytes':sum(c['byte_size'] for c in calls), 'requests':len(calls),'independent_XML_cell_verification':'Not performed in this bounded attempt; decoded cells only, raw hashes verified.', 'pdf_text': 'pdf-readback/pages.json'}
    write(OUT/'inspection.json',summary)
    review = {'status':'inconclusive','candidate_designed':False,'source_ready_for_new_design':False,'strict_PIT':False,'first_vintage_proven':False,'new_accounts':0,
        'observed':f"13 successful GETs acquired two current workbooks (10 sheets) and original methodology documents. Five quarterly panels inventoried; accounting checks {summary['accounting_status']}. Both table wrappers publish the current 2026-06-26 version, despite 2019 URL paths.",
        'explanation':'Current long-table historical values are revisable. Original quarter versions and their historical availability have not been acquired. Investment-income subdivisions are direct/non-direct, not a separately identified portfolio-income series. IIP stocks cannot be treated as income or transaction flows.',
        'memory_application':'H63 eight exact searches retained one company-earnings-forecast legacy hit as a scope mismatch, with ten external missing records. H62 R08 and A203 failures remain unchanged; neither source inventory nor old source readiness is economic permission.',
        'failure_boundary':'Source qualification remains incomplete, not a completed negative strategy result. No economic formula, candidate returns, full Base input preparation, first-vintage or deployment certification. Missing historical cells and any account differences are preserved. No independent raw XML numeric cross-check yet. BOP asset increases carry negative signs while IIP net assets equal assets minus liabilities.',
        'next_action':'Register a new bounded source continuation for observed original quarterly BOP/IIP releases and historical version feasibility; reuse all thirteen acquired URLs, inspect release distinctions and direct/non-direct income boundaries. Independently verify raw selected workbook cells and complete actual Base dependencies before economic design.',
        'reopen_condition':'Same central lane, no duplicate running trial, explicitly bounded remaining or revised resource mandate; actual original quarter/version evidence and complete inputs required before A214 design.'}
    write(OUT/'review.json', review); shutil.copyfile(__file__,OUT/Path(__file__).name)
    print(json.dumps({k:v for k,v in summary.items() if k not in ['sheets','panels','clocks']},ensure_ascii=False))

if __name__=='__main__': main()
