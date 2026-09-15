"""Source85: bounded USDM publication metadata and full retained weekly statistics."""
from copy import deepcopy
from datetime import datetime, timezone
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlencode, urljoin, urlsplit, unquote
import argparse
import json
import re
import shutil
import time
import urllib.request

import quant_research.adapters.central as central_module
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json, write_json, file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger
from aer_treasury_calendar_source import ref

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT/'artifacts/aer-drought-source-v1'
PREP = ROOT/'artifacts/aer-drought-source-preparation-v1'
HISTORY = ROOT/'artifacts/aer-history-v32'
TRIAL = 'AER-DROUGHT-SOURCE-85'
DIRECTION = 'usdm-retained-weekly-source'
HOSTS = {'droughtmonitor.unl.edu', 'www.droughtmonitor.unl.edu', 'usdmdataservices.unl.edu', 'drought.unl.edu'}
SEEDS = [
    ('api_documentation', 'https://droughtmonitor.unl.edu/DmData/DataDownload/WebServiceInfo.aspx'),
    ('methodology', 'https://droughtmonitor.unl.edu/About/WhatistheUSDM.aspx'),
    ('statistics_explanation', 'https://droughtmonitor.unl.edu/About/AbouttheData/StatisticsExplanation.aspx'),
    ('metadata', 'https://droughtmonitor.unl.edu/DmData/Metadata.aspx'),
    ('production_timeline', 'https://drought.unl.edu/Education/Tutorials/usdm/section-six.aspx'),
    ('pdf_archive', 'https://droughtmonitor.unl.edu/DmData/DataArchive.aspx?p=pdf'),
    ('xml_archive', 'https://droughtmonitor.unl.edu/DmData/DataArchive.aspx?p=xml'),
    ('logs_archive', 'https://droughtmonitor.unl.edu/DmData/DataArchive.aspx?p=logs'),
    ('thursday_logs', 'https://droughtmonitor.unl.edu/DmData/DataArchive.aspx?p=logs/ThursCopy'),
    ('map_archive', 'https://droughtmonitor.unl.edu/Maps/MapArchive.aspx'),
    ('sample_directory', 'https://droughtmonitor.unl.edu/DmData/DataArchive.aspx?p=pdf/20210105'),
    ('sample_directory', 'https://droughtmonitor.unl.edu/DmData/DataArchive.aspx?p=pdf/20260714')]
for year in range(2021, 2027):
    for form in [1, 2]:
        query = urlencode({'aoi': 'us', 'startdate': f'1/1/{year}',
            'enddate': '7/16/2026' if year == 2026 else f'12/31/{year}', 'statisticsType': form})
        SEEDS.append((f'area_percent_{year}_format{form}',
            'https://usdmdataservices.unl.edu/api/USStatistics/GetDroughtSeverityStatisticsByAreaPercent?'+query))


def allowed(url):
    p = urlsplit(url)
    return p.scheme == 'https' and p.hostname in HOSTS and p.username is None and p.password is None


class Links(HTMLParser):
    def __init__(self): super().__init__(); self.links = []
    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == 'a' and attrs.get('href'): self.links.append(attrs['href'])


def capture():
    assert Path(central_module.__file__).resolve() == ROOT/'src/quant_research/adapters/central.py'
    store = CentralStore(); ledger = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT)
    before = ledger.status(); state = before['state']; old = deepcopy(ledger.mandate(state))
    assert before == read_json(HISTORY/'lane-before.json')
    assert before['sha256'] == read_json(ROOT/'reports/aer-crop-clock-review.json')['ledger_sha256']
    assert state['lease'] is None and not ledger.handoff(compact=True)['pending_trials']
    assert state['used']['trials'] == old['budget']['trials'] == 84
    assert state['used']['attempts'] == old['budget']['attempts'] == 83
    assert old['plan_allocation'] == {'engineering': 68, 'research': 16}
    assert old['budget']['data_calls']-state['used']['data_calls'] == 89
    assert not OUT.exists() and not PREP.exists()
    preflight = ledger.preflight(); history = store.freeze_tree(HISTORY)
    application = read_json(HISTORY/'history-application.json')
    assert application['query_count'] == 18 and not application['new_strategy_designed']
    contract = ref(ROOT/'docs/adaptive-etf-drought-source.md')
    PREP.mkdir(); write_json(PREP/'lane-before.json', before); write_json(PREP/'real-provider-preflight.json', preflight)
    write_json(PREP/'history-application.json', application)
    for path in [Path(__file__), Path(contract['path'])]: shutil.copyfile(path, PREP/path.name)
    mandate = deepcopy(old); mandate['budget']['trials'] += 1; mandate['budget']['attempts'] += 1
    mandate['plan_allocation'] = {'engineering': 69, 'research': 16}; mandate['requirements_ref'] = contract
    restored = deepcopy(mandate)
    for key in ['budget', 'plan_allocation', 'requirements_ref']: restored[key] = old[key]
    assert restored == old
    for key in ['seconds', 'data_calls', 'storage_bytes']: assert mandate['budget'][key] == old['budget'][key]
    revision = ledger.revise({'mandate': mandate, 'authorization_ref': ref(ROOT/'docs/adaptive-etf-data-ready-continuation.md'),
        'reason': 'One engineering plan and attempt for an independently documented USDM archive/API after18central history queries. Use existing44request capacity; preserve all prior failures, resources and scientific rules.'})
    after = ledger.status(); write_json(PREP/'lane-after-revision.json', after)
    for key in ['used', 'trials', 'exposures', 'confirmations', 'rounds']: assert state[key] == after['state'][key]
    assert after['state']['versions'][:-1] == state['versions']
    write_json(PREP/'preservation.json', {'revision_sha256': revision['sha256'], 'budget_delta': {'trials': 1, 'attempts': 1},
        'all_other_ceilings_and_scientific_rules_unchanged': True, 'all_old_work_and_use_preserved': True})
    prep = store.freeze_tree(PREP)
    memory = ('v32exact I85-C02is ETF liquidity trade-skipping, not meteorological drought; A19605/14related hits are PMI/tail-risk. '
        'One NAS legacy original and one inline-body gap plus ten external gaps remain. Crop81/84failures are not reopened or waived. '
        'USDM observed API/archive/timeline only supports a new source check before anyA207design.')
    ledger.direction({'direction_id': DIRECTION, 'mechanism': 'USDM 周度干旱原统计及发布档案核对',
        'difference': 'A separate final-map workflow and documented national area-statistics source; no crop-report values or economic rule inherited.',
        'scope': {'assets': ['159985.SZ'], 'holding_sessions': 1, 'max_gross': 1., 'tushare_points': 8000},
        'data_status': 'backfillable', 'first_falsifier': 'Missing weeks, ambiguous area/category meaning, undocumented first-availability or map/statistic contradiction blocks source qualification.',
        'priority_reason': 'Actual official REST methods, dated archive directories, release-process and no-retroactive-map statements provide a bounded testable source route.',
        'memory_query': 'drought', 'memory_application': memory, 'history_refs': [history, prep]})
    ledger.decide({'mode': 'focused', 'direction_id': DIRECTION,
        'reason': 'Inspect retained USDM national fields and metadata before any economic design.',
        'next_action': 'Capture documented API periods, observed metadata/archives and limited explicitly linked national map samples; retain all gaps and versions.'})
    plan = {'trial_id': TRIAL, 'direction_id': DIRECTION, 'kind': 'diagnostic', 'stage': 'source_check',
        'window': {'start': '2021-07-01', 'end': '2026-07-16'},
        'expected': 'Retained weekly national statistics and clear metadata may support a subsequent complete-input validation; current inspection alone cannot grant readiness.',
        'falsifier': 'Unavailable or contradictory archive/period/statistic; missing original release or geography identity; any inferred qualification from sparse sample or policy alone.',
        'resources': {'seconds': 3600., 'data_calls': 44, 'storage_bytes': 536870912},
        'diagnostic_question': 'What exact weekly USDM original data, units, publication and version evidence are available across the realBase span?',
        'memory_application': memory, 'diagnostic_code_ref': ref(__file__), 'data_refs': [history, prep, contract],
        'source_contract': {'seeds': SEEDS, 'allowed_hosts': sorted(HOSTS), 'per_response_byte_cap': 8388608,
            'total_byte_cap': 100663296, 'max_requests': 44, 'timeout_seconds': 20, 'retries': 0,
            'follow_only_observed_xml_names': ['conus.xml', 'total.xml'], 'maximum_national_pdf_samples': 6,
            'source_ready_for_development': False, 'candidate_designed': False, 'first_vintage_certified': False}}
    ledger.plan(plan); token = ledger.claim(TRIAL, owner='primary-agent-drought-source', lease_seconds=3600)['token']
    OUT.mkdir(); write_json(OUT/'execution.json', {'token': token, 'started_at': datetime.now(timezone.utc).isoformat()})
    write_json(OUT/'plan.json', plan); shutil.copyfile(__file__, OUT/Path(__file__).name)
    class RestrictedRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, req, fp, code, msg, headers, newurl):
            assert allowed(newurl), 'Unexpected redirect host'
            return super().redirect_request(req, fp, code, msg, headers, newurl)
    opener = urllib.request.build_opener(RestrictedRedirect()); rows = []; received = 0; seen = set(); pdfs = 0
    queue = [{'kind': kind, 'url': url, 'parent': None} for kind, url in SEEDS]
    while queue and len(rows) < 44:
        item = queue.pop(0); url = item['url']
        if url in seen: continue
        assert allowed(url); seen.add(url); started = time.perf_counter()
        row = {**item, 'request_performed': True, 'captured_at': datetime.now(timezone.utc).isoformat()}
        try:
            request = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0', 'Accept': 'text/csv,text/html,application/xml,application/pdf'})
            with opener.open(request, timeout=20) as response:
                raw = response.read(8388609)
                row.update(final_url=response.url, http_status=response.status, content_type=response.headers.get('Content-Type', ''),
                    http_date=response.headers.get('Date'), http_last_modified=response.headers.get('Last-Modified'))
            received += len(raw); path = OUT/'raw'/f'{len(rows):03}.bin'; path.parent.mkdir(exist_ok=True); path.write_bytes(raw)
            row.update(file=path.relative_to(OUT).as_posix(), sha256=file_hash(path), bytes=len(raw))
            assert len(raw) <= 8388608 and received <= 100663296
            row['status'] = 'received'
            if item['kind'] in ['xml_archive', 'sample_directory']:
                parser = Links(); parser.feed(raw.decode('utf-8'))
                links = [urljoin(row['final_url'], href) for href in parser.links]
                row['visible_relevant_links'] = []
                for link in dict.fromkeys(links):
                    name = unquote(urlsplit(link).path).rsplit('/', 1)[-1]
                    xml = item['kind'] == 'xml_archive' and name.lower() in ['conus.xml', 'total.xml']
                    pdf = item['kind'] == 'sample_directory' and re.fullmatch(r'20\d{6}_(?:conus|total|usdm|us)(?:_(?:trd|cat))?\.pdf', name, re.I)
                    if not allowed(link) or not (xml or pdf): continue
                    row['visible_relevant_links'].append(link)
                    if xml or pdfs < 6:
                        queue.append({'kind': 'retained_xml' if xml else 'national_pdf', 'url': link,
                            'parent': {'url': row['final_url'], 'sha256': row['sha256']}})
                        if pdf: pdfs += 1
        except Exception as exc:
            row.update(status='unavailable', error_type=type(exc).__name__, error=str(exc)[:500])
        row['seconds'] = time.perf_counter()-started; rows.append(row)
        write_json(OUT/'capture-receipt.json', {'sources': rows, 'calls': len(rows), 'received_bytes': received,
            'queue': queue, 'complete': not queue})
        print(json.dumps({k: row.get(k) for k in ['kind', 'status', 'bytes', 'error_type']}), flush=True)


def finish():
    store = CentralStore(); ledger = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT)
    execution = read_json(OUT/'execution.json'); review = read_json(OUT/'review.json'); receipt = read_json(OUT/'capture-receipt.json')
    assert ledger.status()['state']['trials'][TRIAL]['status'] == 'running'
    assert not review['source_ready_for_development'] and not review['candidate_designed'] and review['candidate_returns'] is None
    bundle = store.freeze_tree(OUT)
    ledger.finish(execution['token'], outcome={'finding': review, 'evidence_refs': [bundle]},
        usage={'seconds': (datetime.now(timezone.utc)-datetime.fromisoformat(execution['started_at'])).total_seconds(),
            'data_calls': receipt['calls'], 'storage_bytes': sum(p.stat().st_size for p in OUT.rglob('*') if p.is_file())},
        reflection={k: review[k] for k in ['observed', 'explanation', 'memory_application', 'failure_boundary', 'next_action']})
    ledger.converge({'direction_id': DIRECTION, 'verdict': 'inconclusive', 'reason': review['explanation'],
        'failure_boundary': review['failure_boundary'], 'reopen_condition': review['reopen_condition'], 'next_action': review['next_action']})
    summary = {'result': review, 'evidence_ref': bundle, 'handoff': ledger.handoff(compact=True)}
    path = ROOT/'reports/aer-drought-source.json'; write_json(path, summary)
    obj = store.stage_object(path); store.register_objects([obj]); assert read_json(store.resolve(obj['sha256'])) == summary
    print(json.dumps({'source_ready_for_development': False, 'evidence_ref': bundle, 'handoff': summary['handoff']}, ensure_ascii=False))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(); parser.add_argument('action', choices=['capture', 'finish']); args = parser.parse_args()
    (capture if args.action == 'capture' else finish)()
