"""Qualify published FX loan/deposit quantities before designing a strategy."""
from copy import deepcopy
import json
from pathlib import Path
import re
import shutil
import time

import pandas as pd

from aer_pmi_components_source import Page, ref
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json, write_json, file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / 'artifacts/aer-credit-common-source-v1'
OUT = ROOT / 'artifacts/aer-foreign-currency-source-v1'
TRIAL = 'AER-FOREIGN-CURRENCY-SOURCE-52'
FIELDS = {'loan': '贷款', 'deposit': '存款'}
NUMBER = r'([0-9]+(?:\.[0-9]+)?)(万亿|亿)美元'
LABEL = r'(\d+月份?|当月|全年|上半年|前三季度|前[一二两三四五六七八九十]+个月|[一二三四]季度)'


def usd_amount(number, unit):
    return float(number) * (10000. if unit == '万亿' else 1.)


def period_kind(label, month):
    number = int(month[-2:])
    if label in ['当月', f'{number}月', f'{number}月份']: return 'monthly'
    expected = {'全年':12, '上半年':6, '前三季度':9, '一季度':3,
        '前两个月':2, '前三个月':3, '前四个月':4, '前五个月':5, '前六个月':6,
        '前七个月':7, '前八个月':8, '前九个月':9, '前十个月':10, '前十一个月':11,
        '前十二个月':12}
    assert label in expected and expected[label] == number, 'unknown or inconsistent FX-flow period: '+label
    return 'ytd'


def extract_fx(raw, month):
    page = Page(); page.feed(raw); text = re.sub(r'\s+', '', ''.join(page.text))
    row = {'month': month}
    for field, label in FIELDS.items():
        balances = list(re.finditer(r'(?<!本)外币'+label+'余额'+NUMBER, text))
        assert len(balances) == 1, 'missing/ambiguous FX '+field+' balance'
        match = balances[0]; row[field+'_balance'] = usd_amount(*match.groups())
        assert row[field+'_balance'] > 0
        row[field+'_balance_printed'] = match.group(0)
        tail = text[match.end():]
        section = re.search(r'[一二三四五六七八九十]+、', tail)
        if section: tail = tail[:section.start()]
        found = re.findall(LABEL+r'[，,]?(?:金融机构)?外币'+label+r'(增加|减少)'+NUMBER, tail)
        assert found, 'FX '+field+' flow absent after balance'
        for kind in ['monthly', 'ytd']:
            row[field+'_'+kind] = None; row[field+'_'+kind+'_label'] = None
        for period, sign, number, unit in found:
            kind = period_kind(period, month); key = field+'_'+kind
            value = usd_amount(number, unit) * (-1. if sign == '减少' else 1.)
            assert row[key] is None or row[key] == value, 'conflicting printed FX flow'
            row[key] = value; row[key+'_label'] = period
    return row, text


def monthly_flows(frame):
    """Prefer an explicit monthly flow; a YTD update becomes the next seed."""
    output = []; lineage = []; previous = None
    cumulative = {f:None for f in FIELDS}; dependencies = {f:[] for f in FIELDS}
    for row in frame.sort_values('month').to_dict('records'):
        month = pd.Period(row['month'], 'M'); digest = row['original_sha256']
        if previous is None or month != previous+1 or month.month == 1:
            cumulative = {f:None for f in FIELDS}; dependencies = {f:[] for f in FIELDS}
        result = {k:row[k] for k in ['month','release_at','available_at','original_sha256','loan_balance','deposit_balance']}
        for field in FIELDS:
            monthly = row[field+'_monthly']; ytd = row[field+'_ytd']
            if pd.notna(monthly):
                value = monthly; sources = [digest]; basis = 'printed_monthly'
            elif pd.notna(ytd) and month.month == 1:
                value = ytd; sources = [digest]; basis = 'january_ytd_is_monthly'
            elif pd.notna(ytd) and cumulative[field] is not None:
                value = ytd-cumulative[field]; sources = [*dependencies[field],digest]; basis = 'chronological_ytd_difference'
            else:
                value = None; sources = []; basis = 'unavailable_predecessor'
            result[field+'_change'] = value; result[field+'_basis'] = basis
            lineage.append({'month':str(month),'field':field+'_change','source_sha256':list(dict.fromkeys(sources)),
                'available_at':str(row['available_at']),'basis':basis})
            if pd.notna(ytd):
                cumulative[field] = ytd; dependencies[field] = [digest]
            elif pd.notna(monthly) and cumulative[field] is not None:
                cumulative[field] += monthly; dependencies[field].append(digest)
            elif pd.notna(monthly) and month.month == 1:
                cumulative[field] = monthly; dependencies[field] = [digest]
            else:
                cumulative[field] = None; dependencies[field] = []
        output.append(result); previous = month
    columns=['month','release_at','available_at','original_sha256','loan_balance','deposit_balance',
             'loan_change','loan_basis','deposit_change','deposit_basis']
    return pd.DataFrame(output,columns=columns), lineage


def main():
    ledger = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT)
    before = ledger.status()['state']; original = deepcopy(ledger.mandate(before)); mandate = deepcopy(original)
    assert before['lease'] is None and TRIAL not in before['trials'] and not OUT.exists()
    assert before['used']['trials'] == 51 and original['budget']['trials'] == 52
    assert original['plan_allocation'] == {'engineering':39,'research':13}
    mandate['plan_allocation'] = {'engineering':40,'research':12}
    assert {k:v for k,v in mandate.items() if k!='plan_allocation'} == {k:v for k,v in original.items() if k!='plan_allocation'}
    ledger.revise({'mandate':mandate,'reason':'Move one unused research plan to source qualification; original total52 and all other resources, criteria and historical usage retained.',
        'authorization_ref':ref(ROOT/'docs/adaptive-etf-data-ready-continuation.md')})
    revised = ledger.status()['state']
    for key in ['used','trials','exposures','confirmations','rounds']: assert before[key] == revised[key]
    store = CentralStore(); history = store.freeze_tree(ROOT/'artifacts/aer-history-v19')
    direction = 'pboc-foreign-currency-bank-quantity-source'
    ledger.direction({'direction_id':direction,'mechanism':'央行外币存贷款原始余额与增减的来源和统计口径核验',
        'difference':'Foreign-currency bank quantities are not I98/I130 FX-price and global-risk indicators, I194-R08 currency translation, or A201/A202 RMB credit/deposit components. Source only.',
        'scope':{'assets':mandate['constraints']['assets'],'holding_sessions':20,'max_gross':1.,'tushare_points':8000},
        'data_status':'backfillable','first_falsifier':'Any missing required month/field, unavailable predecessor, wrong unit/period, or timestamp/hash defect blocks source completeness.',
        'priority_reason':'The retained original PBOC pages print both quantities and actual monthly or YTD changes; no new network calls are needed.',
        'memory_query':'外币','memory_application':'Eight current queries and exact I98/I130/R08 records retained. Not global novelty;10 external legacy document gaps remain. FX bank aggregates include nonbanks, multiple currencies and preliminary values.'})
    ledger.decide({'mode':'focused','direction_id':direction,'reason':'Qualify source fields before deciding whether an economic study is justified.',
        'next_action':'Read63 original releases; audit62 monthly quantities, periods, units and source dependencies without trading design.'})
    ledger.plan({'trial_id':TRIAL,'direction_id':direction,'kind':'diagnostic','stage':'source_check',
        'window':{'start':'2021-03-01','end':'2026-05-31'},
        'expected':'Four FX quantity fields may be complete; preserve published monthly flows when both monthly and YTD figures exist.',
        'falsifier':'Any absent required field, wrong date/period or future dependency prevents source qualification.',
        'resources':{'seconds':600.,'data_calls':0,'storage_bytes':16777216},
        'memory_application':'Source-only use of the final transferred plan; no new strategy or outcome quota.',
        'diagnostic_question':'Are published FX loan/deposit balances and changes complete and causally dated, without claiming a corporate capital-flow or pure-USD-debt identity?',
        'diagnostic_code_ref':ref(__file__), 'data_refs':[history,ref(SOURCE/'artifact_bundle.json'),ref(SOURCE/'source-proofs.json'),ref(ROOT/'tools/aer_pmi_components_source.py')],
        'source_contract':{'raw_releases':63,'required_months':62,'fields':['loan_balance','deposit_balance','loan_change','deposit_change'],
            'units':'USD100million as printed, including other foreign currencies converted to USD',
            'monthly_rule':'Prefer printed monthly. Otherwise current YTD minus available predecessor, with January as monthly. Current YTD seeds later differences even when this row also prints monthly.',
            'availability':'Original timestamp floored at20:00 Asia/Shanghai on release date; capture happened later.',
            'semantic_boundary':'Bank aggregates include nonbank financial institutions; not total dollar debt, pure corporate debt, a financing gap or net international capital flows. Changes may include revisions and FX conversion.',
            'candidate_returns_forbidden':True}})
    token = ledger.claim(TRIAL,owner='primary-agent-fx-quantity-source',lease_seconds=900)['token']
    OUT.mkdir(); started=time.perf_counter(); finished=False
    try:
        records=read_json(SOURCE/'source-proofs.json')
        assert [r['observation_month'] for r in records] == [str(p) for p in pd.period_range('2021-03','2026-05',freq='M')]
        rows=[]; proofs=[]; errors=[]
        for record in records:
            month=record['observation_month']
            try:
                source=store.resolve(record['sha256']); row,text=extract_fx(source.read_text(encoding='utf-8'),month)
                stamp=record['release_timestamp_text']; assert stamp and re.sub(r'\s+','',stamp) in text
                release=pd.Timestamp(stamp); assert release>pd.Period(month,'M').end_time
                row.update(release_at=release,available_at=max(release,release.normalize()+pd.Timedelta(hours=20)),original_sha256=record['sha256'])
                dest=OUT/'raw'/(month+'.html');dest.parent.mkdir(exist_ok=True);shutil.copyfile(source,dest);assert file_hash(dest)==record['sha256']
                rows.append(row);proofs.append({**record,'fx_raw_file':dest.relative_to(OUT).as_posix()})
            except (AssertionError,ValueError,OSError) as exc:
                errors.append({'month':month,'error':type(exc).__name__+': '+str(exc)})
        frame=pd.DataFrame(rows) if rows else pd.DataFrame(columns=['month','available_at','original_sha256'])
        frame.to_parquet(OUT/'printed_fx_quantities.parquet',index=False)
        monthly,lineage=monthly_flows(frame);monthly=monthly.loc[monthly.month>='2021-04'].reset_index(drop=True)
        monthly.to_parquet(OUT/'release_based_fx_quantities.parquet',index=False)
        availability=frame.set_index('original_sha256').available_at.to_dict()
        for row in lineage: assert all(availability[h]<=pd.Timestamp(row['available_at']) for h in row['source_sha256'])
        fields=['loan_balance','deposit_balance','loan_change','deposit_change']
        expected_months={str(p) for p in pd.period_range('2021-04','2026-05',freq='M')}
        gaps=sorted((expected_months-set(monthly.month)) | set(monthly.loc[monthly[fields].isna().any(axis=1),'month']))
        ready=len(frame)==63 and len(monthly)==62 and not errors and not gaps
        result={'status':'inconclusive' if ready else 'blocked_qualification','source_ready_for_development':ready,
            'source_qualified_fields':fields if ready else [],'original_releases':len(frame),'required_months':len(monthly),
            'errors':errors,'missing_months':gaps,'basis_counts':{f:monthly[f+'_basis'].value_counts().to_dict() for f in FIELDS},
            'panel_ref':ref(OUT/'release_based_fx_quantities.parquet'),'source_dependencies_verified':True,
            'new_market_calls':0,'candidate_designed':False,'candidate_returns':None,
            'limitations':['Includes nonbank institutions and multiple currencies converted to USD; does not identify pure corporate dollar debt or net cross-border capital flows.',
                'Printed balances have original rounding; balance differences need not equal published flows. No forced reconciliation.',
                'Cumulative differences may include revisions. Later-captured original pages do not certify contemporaneous acquisition.',
                'Quantity measurement alone does not identify a causal funding shock or demonstrate tradable incremental information.'],
            'next_action':'If complete, review a distinct economic hypothesis and preregister any next bounded allocation before a new study; preserve source and historical gaps.'}
        write_json(OUT/'result.json',result);write_json(OUT/'source-proofs.json',proofs);write_json(OUT/'monthly-source-lineage.json',lineage)
        write_json(OUT/'allocation-preservation.json',{'used_before':before['used'],'used_after_revision':revised['used'],'allocation':mandate['plan_allocation'],'total_budget_unchanged':mandate['budget']==original['budget']})
        shutil.copyfile(__file__,OUT/Path(__file__).name);bundle=store.freeze_tree(OUT)
        ledger.finish(token,outcome={'finding':result,'evidence_refs':[bundle]},usage={'seconds':time.perf_counter()-started,'data_calls':0,'storage_bytes':sum(p.stat().st_size for p in OUT.rglob('*') if p.is_file())},
            reflection={'observed':f'FX quantities ready={ready},originals{len(frame)}/63,monthly{len(monthly)}/62.',
                'explanation':'Monthly FX changes take precedence over co-printed YTD; YTD updates seed later causal differences. USD units and bank/nonbank scope remain explicit.',
                'memory_application':'Preserve I98/I130 FX-price and R08 translation history; no candidate or new economic mechanism counted.',
                'failure_boundary':'; '.join(result['limitations']),'next_action':result['next_action']})
        finished=True
        ledger.converge({'direction_id':direction,'verdict':'inconclusive','reason':'Source qualification finished without an economic return test.',
            'failure_boundary':'Availability is not evidence of a tradeable causal mechanism.','reopen_condition':'Specific new original evidence or diagnosed source defect.','next_action':result['next_action']})
        write_json(ROOT/'reports/aer-foreign-currency-source.json',{'result':result,'evidence_ref':bundle,'handoff':ledger.handoff(compact=True)})
        print(json.dumps(result,ensure_ascii=False))
    except Exception as exc:
        if not finished:ledger.fail(token,kind='implementation',reason=type(exc).__name__+': '+str(exc))
        raise


if __name__ == '__main__':main()
