"""Source155: frozen SAFE clocks and complete actual Base input preparation."""
from copy import deepcopy
from datetime import datetime, timezone
from pathlib import Path
import argparse
import json
import shutil
import subprocess
import sys

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json, write_json, file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT/'artifacts/aer-safe-input-source-v1'
PREP = ROOT/'artifacts/aer-safe-input-preparation-v1'
TRIAL = 'AER-SAFE-INPUT-SOURCE-155'
OLD_DIRECTION = 'safe-bank-conversion-cross-border-full-monthly-originals'
DIRECTION = 'safe-bank-conversion-cross-border-actual-daily-input'
PARENT = '80a4a18ea82524b59d53f89a695cc14737df69ef'
BEFORE = 'e2af79b4047ff933dcd4a9f47b6a815a19bae0074ad3a257912112af54b69a43'
SECONDS = 900
CAP = 300*1024**2
CODE = ['tools/aer_safe_input_source.py', 'tools/aer_safe_input_prepare.py',
        'docs/adaptive-etf-safe-input-source.md', 'tools/aer_safe_monthly_verify.py',
        'tools/aer_safe_monthly_inspect.py', 'tools/aer_credit_tail_inputs.py']
MONTHS = [f'{y}-{m:02}' for y in range(2021, 2027) for m in range(1, 13) if f'{y}-{m:02}' <= '2026-07']
FIELDS = sorted(f'{table}_{currency}_{side}' for table in ['conversion', 'cross_border']
                for currency in ['CNY', 'USD'] for side in ['receipts', 'payments'])


def ref(p): return {'path': str(p), 'sha256': file_hash(p)}
def now(): return datetime.now(timezone.utc).isoformat()
def ledger(): return MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT)
def git(*args): return subprocess.check_output(['git', *args], cwd=ROOT, text=True, encoding='utf-8').strip()


def start():
    s = CentralStore(); l = ledger(); before = l.status(); state = before['state']; h = l.handoff(compact=True)
    old = deepcopy(l.mandate(state)); previous = read_json(ROOT/'reports/aer-safe-history-review.json')
    assert before['sha256'] == BEFORE == previous['ledger_sha256'] and git('rev-parse', 'HEAD') == PARENT
    assert h['mode'] == 'waiting_data' and h['lease'] is None and not h['pending_trials'] and h['next_round'] == 214
    assert state['used']['trials'] == old['budget']['trials'] == 154 and state['used']['attempts'] == old['budget']['attempts'] == 153
    assert old['plan_allocation'] == {'engineering': 131, 'research': 23}
    assert h['budget_remaining']['seconds'] >= SECONDS and h['budget_remaining']['storage_bytes']+256*1024**2 >= CAP
    assert state['directions'][OLD_DIRECTION]['status'] == 'active' and not PREP.exists() and not OUT.exists()
    post = read_json(s.resolve('9a4b85fc68fded649bf5a28727d9f8d11dbd4717c262ea7178b162c3ad0f2747'))['files']
    postproof = read_json(s.resolve(post['post-commit.json']['sha256']))
    assert postproof['git_head'] == PARENT and postproof['ledger_sha256'] == BEFORE and postproof['git_clean']
    sources = {key: state['trials'][trial]['outcome']['evidence_refs'][0] for key, trial in
               [('154', 'AER-SAFE-HISTORY-SOURCE-154'), ('150', 'AER-CREDIT-TAIL-SOURCE-150')]}
    manifests = {k: read_json(s.resolve(v['sha256']))['files'] for k, v in sources.items()}
    market_selection = {n: o for n, o in manifests['150'].items() if n.startswith('inputs/market148/')}
    assert len(market_selection) == 565 and sum(o['byte_size'] for o in market_selection.values()) == 193932447
    market = read_json(s.resolve(manifests['150']['market-validation.json']['sha256']))
    articles = read_json(s.resolve(manifests['154']['full-monthly-inventory.json']['sha256']))['articles']
    assert [a['month'] for a in articles] == MONTHS
    names = ['full-monthly-inventory.json', 'common-field-inventory.json', 'inspection-summary.json',
             'published-current-comparison.json', 'original-cumulative-comparison.json', 'review.json',
             'network-calls.json', 'inputs/source153/network-calls.json']
    selected = {n: manifests['154'][n] for n in names}; calls = []
    for n in ['network-calls.json', 'inputs/source153/network-calls.json']:
        calls += read_json(s.resolve(manifests['154'][n]['sha256']))['calls']
    originals = []
    for a in articles:
        c = next(c for c in calls if c.get('url') == a['url']); assert c['status'] == 200 and c.get('finished_at')
        refs = {}
        for key, obj in [('body', a['original_ref']), ('headers', c['headers_ref'])]:
            matches = [n for n, o in manifests['154'].items() if o['sha256'] == obj['sha256']]
            assert matches
            name = min(matches, key=lambda n: (len(n), n)); selected[name] = manifests['154'][name]; refs[key] = name
        originals.append({'month': a['month'], 'url': a['url'], 'members': refs, 'call': c})
    assert len(originals) == 67 and sum(o['byte_size'] for o in selected.values()) < 16*1024**2
    PREP.mkdir(); write_json(PREP/'lane-before.json', before); write_json(PREP/'handoff-before.json', h)
    cmd = [sys.executable, '-B', '-m', 'quant_research.cli', 'storage', 'search', '--lane', 'adaptive_etf_rotation', '--query', '结售汇', '--limit', '50']
    p = subprocess.run(cmd, cwd=ROOT, capture_output=True, timeout=120)
    (PREP/'search-stdout.txt').write_bytes(p.stdout); (PREP/'search-stderr.txt').write_bytes(p.stderr)
    write_json(PREP/'search-process.json', {'command': cmd, 'returncode': p.returncode,
        'previous_goal_turn': 'Progress: Source154 completed67 national originals/1160 printed-value audit, single budget charge, NAS archive, Git80a4a18 and fresh-process post. All processes terminal.'})
    assert p.returncode == 0; search = json.loads(p.stdout.decode('utf-8-sig')); assert search['continuous']['ledger_sha256'] == BEFORE
    write_json(PREP/'storage-search.json', search)
    memory = state['trials']['AER-SAFE-HISTORY-SOURCE-154']['outcome']['finding']['memory_application']+' Continue exact source scope with actual complete Base preparation and separate page-publication/captured-version clocks. No new formula or first-vintage certification.'
    mandate = deepcopy(old); mandate['budget']['trials'] += 1; mandate['budget']['attempts'] += 1
    mandate['budget']['storage_bytes'] += 256*1024**2; mandate['plan_allocation']['engineering'] += 1
    mandate['requirements_ref'] = ref(ROOT/CODE[2])
    pf = {'sources': sources, 'review154_ref': previous['review_ref'], 'market_selection': market_selection,
        'source154_selection': selected, 'originals': originals, 'market': market, 'memory_application': memory,
        'git_parent': PARENT, 'before_sha256': BEFORE, 'code_refs': {n: ref(ROOT/n) for n in CODE},
        'tracked_source_hashes': {n: file_hash(ROOT/n) for n in git('ls-files', 'src').splitlines()},
        'search_counts': {'legacy': len(search['legacy']['matches']), 'continuous': len(search['continuous']['matches']),
            'truncated': search['legacy']['results_truncated'], 'external_scan': search['legacy']['external_scan']}}
    write_json(PREP/'preflight.json', pf); write_json(PREP/'mandate.json', mandate)
    for name in CODE:
        dest = PREP/'code'/name; dest.parent.mkdir(parents=True, exist_ok=True); shutil.copyfile(ROOT/name, dest)
    prep = s.freeze_tree(PREP)
    l.revise({'mandate': mandate, 'authorization_ref': ref(ROOT/'docs/adaptive-etf-data-ready-continuation.md'),
        'reason': 'Source154 completed original coverage. Add one engineering plan/attempt and256MiB to restore193.9MB complete market inputs and verify frozen daily clocks; no provider requests, no time addition, no old refunds or scientific changes.'})
    revised = l.status()['state']; expected = deepcopy(state['directions']); expected[OLD_DIRECTION]['status'] = 'prior_mandate'
    assert revised['directions'] == expected and revised['versions'][:-1] == state['versions']
    for key in ['used', 'trials', 'exposures', 'rounds', 'confirmations']: assert revised[key] == state[key]
    original = state['directions'][OLD_DIRECTION]
    direction = {k: deepcopy(original[k]) for k in ['mechanism', 'scope', 'data_status', 'first_falsifier', 'memory_query']}
    direction.update(direction_id=DIRECTION, difference='Same source mechanism administratively reopened for complete actual market preparation and frozen daily field/version clocks.',
        priority_reason='Verify full declared inputs before any A214 economic design.', memory_application=memory,
        history_refs=[sources['154'], previous['review_ref'], prep],
        reopening={'reason': 'Completed67 originals still require actual full Base input preparation; single budget revision moved old direction to prior_mandate.',
            'evidence_refs': [sources['154'], previous['review_ref'], prep]})
    l.direction(direction)
    plan = {'trial_id': TRIAL, 'direction_id': DIRECTION, 'kind': 'diagnostic', 'stage': 'source_check',
        'window': {'start': '2021-07-01', 'end': '2026-07-16'},
        'resources': {'seconds': SECONDS, 'data_calls': 0, 'storage_bytes': CAP},
        'expected': 'Full44carrier actual preparation and all1222 daily source selections can be verified under explicit retained-page clocks; conservative captured-version coverage remains separately measured.',
        'falsifier': 'Missing field/version, stale source, incompatible market identity/target/mask or a future dependency prevents full declared-view input admission.',
        'diagnostic_question': 'Which frozen source-clock views support all actual Base dates with complete unchanged real market inputs?',
        'diagnostic_code_ref': ref(__file__), 'memory_application': memory, 'data_refs': [*sources.values(), prep],
        'source_contract': {'months': MONTHS, 'fields': FIELDS, 'market_members': 565, 'carriers': 44, 'requests': 0,
            'page_clock': 'max(own RELEASETIME, own date20:00 Asia/Shanghai); date-only next local midnight. Explicit retained-version assumption.',
            'version_clock': 'max(page clock, actual response finished_at, valid HTTP Last-Modified); no presumed earlier byte availability.',
            'cutoff': '23:59 Asia/Shanghai each actual formation date; latest visible report month only.',
            'max_publication_age_calendar_days': 62, 'missing': 'Unavailable and NaN, never zero or future/stale fill.',
            'candidate_designed': False, 'new_accounts': 0, 'first_vintage_certified': False, 'deployment_allowed': False}}
    l.decide({'mode': 'focused', 'direction_id': DIRECTION, 'reason': plan['expected'], 'next_action': 'Restore complete NAS inputs and execute actual provider preparation plus two independently checked source-clock views.'})
    l.plan(plan); token = l.claim(TRIAL, owner='primary-agent-safe-input', lease_seconds=1800)['token']
    OUT.mkdir(); write_json(OUT/'plan.json', plan); write_json(OUT/'execution.json', {'token': token, 'started_at': now()})
    shutil.copytree(PREP, OUT/'provenance/preparation'); write_json(OUT/'preparation-ref.json', prep)
    print(json.dumps({'trial': TRIAL, 'preparation_ref': prep, 'source_members': len(selected), 'market_members': 565, 'search_counts': pf['search_counts']}, ensure_ascii=False), flush=True)


def finish():
    s = CentralStore(); l = ledger(); pf = read_json(PREP/'preflight.json'); e = read_json(OUT/'execution.json'); r = read_json(OUT/'review.json')
    assert l.status()['state']['trials'][TRIAL]['status'] == 'running' and not r['candidate_designed'] and r['new_accounts'] == 0
    for n in CODE: assert file_hash(ROOT/n) == pf['code_refs'][n]['sha256']
    for n, digest in pf['tracked_source_hashes'].items(): assert file_hash(ROOT/n) == digest
    usage = {'seconds': (datetime.now(timezone.utc)-datetime.fromisoformat(e['started_at'])).total_seconds(),
             'data_calls': 0, 'storage_bytes': sum(p.stat().st_size for p in OUT.rglob('*') if p.is_file())}
    assert usage['seconds'] <= SECONDS and usage['storage_bytes'] <= CAP
    l.heartbeat(e['token'], lease_seconds=1800); bundle = s.freeze_tree(OUT)
    l.finish(e['token'], outcome={'finding': r, 'evidence_refs': [bundle]}, usage=usage,
             reflection={k: r[k] for k in ['observed', 'explanation', 'memory_application', 'failure_boundary', 'next_action']})
    l.converge({'direction_id': DIRECTION, 'verdict': 'inconclusive', 'reason': r['explanation'],
        'failure_boundary': r['failure_boundary'], 'reopen_condition': r['reopen_condition'], 'next_action': r['next_action']})
    report = {'result': r, 'evidence_ref': bundle, 'preparation_ref': ref(PREP/'artifact_bundle.json'), 'usage': usage, 'handoff': l.handoff(compact=True)}
    path = ROOT/'reports/aer-safe-input-source.json'; write_json(path, report); obj = s.stage_object(path); s.register_objects([obj])
    assert read_json(s.resolve(obj['sha256'])) == report
    print(json.dumps({'source_ref': bundle, 'usage': usage, 'ledger_sha256': report['handoff']['ledger_sha256'], 'mode': report['handoff']['mode']}), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(); parser.add_argument('action', choices=['start', 'finish'])
    {'start': start, 'finish': finish}[parser.parse_args().action]()
