"""Publish the exact v47-v50 history review without opening an economic trial."""
from copy import deepcopy
from pathlib import Path
import ast
import json
import shutil
import subprocess
import sys

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import file_hash, read_json, write_json
from quant_research.continuity.central_ledger import MySQLResearchLedger

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'artifacts/aer-direction-history-review-v1'
KEY='adaptive_etf_rotation/data-ready-directions-v47-v50'
PRIOR='08e5d85a097e6ed4edd423433889011b7a841d958bbf9750d6b71c94450b4517'
PARENT='9d850d0d94ef5064d9d6174a5b5e07d35a4f504c'
PROJECT=['tools/aer_direction_history_review.py','reports/aer-direction-history-review.md',
         'docs/agent-handoff.md','docs/development-plan.md']
REPORT='reports/aer-direction-history-review.json'
NEXT=('Select a materially different economic mechanism after fresh central history retrieval and exact definition review. '
      'A197 already tested covariance tracking loss against native minimum-fee estimates; do not repeat its fee diagnostic, '
      'lower its penalty, or tune adjacent hold/cadence/score thresholds. I77-D01 failed the I78 target reconstruction. '
      'The qualified energy core remains available, but a proxy substitution for A209/R14/A210 is not an independent mechanism. '
      'No A211 or trial132 is selected. Any newly required input must pass real-data qualification before formula design; '
      'use the same ledger and bounded budget revision, preserving all scientific gates and prior failures.')

def git(*args):
    return subprocess.check_output(['git',*args],cwd=ROOT,text=True,encoding='utf-8').strip()

def main():
    s=CentralStore();l=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT)
    if '--post-commit' in sys.argv:
        report=read_json(ROOT/REPORT);body,revision=s.get('history_review',KEY)
        assert revision==report['history_review_revision'] and body==report['central_body']
        assert l.status()['sha256']==report['ledger_sha256'] and not git('status','--porcelain')
        assert git('rev-parse','HEAD^')==PARENT
        assert set(git('diff-tree','--no-commit-id','--name-only','-r','HEAD').splitlines())==set(PROJECT+[REPORT])
        for name,ref in read_json(s.resolve(body['review_bundle']['sha256']))['files'].items():
            if name.startswith('project/'):
                assert file_hash(ROOT/name[len('project/'):])==ref['sha256']
        obj=s.stage_object(ROOT/REPORT);obj['sources']=['quant-research:'+REPORT];s.register_objects([obj])
        assert read_json(s.resolve(obj['sha256']))==report
        proof={'git_head':git('rev-parse','HEAD'),'parent':PARENT,'changed_files':PROJECT+[REPORT],
               'report_object':obj,'ledger_sha256':report['ledger_sha256'],'project_hashes_match':True,'git_clean':True}
        dest=ROOT/'artifacts/aer-direction-history-post-v1';assert not dest.exists();dest.mkdir()
        write_json(dest/'post-commit.json',proof);ref=s.freeze_tree(dest)
        print(json.dumps({'post_commit':proof['git_head'],'proof_ref':ref,'ledger_sha256':report['ledger_sha256']},ensure_ascii=False));return
    before=read_json(ROOT/'artifacts/aer-history-v50/lane-before.json')
    assert before['sha256']==PRIOR and l.status()==before and before['state']['lease'] is None
    handoff=l.handoff(compact=True);assert not handoff['pending_trials'] and handoff['next_round']==211
    assert git('rev-parse','HEAD')==PARENT and not git('diff','--','src','tools/aer_development_evaluation.py')
    assert not OUT.exists();OUT.mkdir()
    write_json(OUT/'lane-before.json',before)
    native=read_json(ROOT/'artifacts/aer-history-v50/current-native-verification.json')
    assert native['new_accounts']==0 and len(native['comparisons'])==24
    assert native['decision_counts']['information_retained']==native['decision_counts']['no_correlation_retained']==0
    result=read_json(ROOT/'artifacts/aer-history-v50/current-originals/6c1efbbbbda754b66bae25e51efdd431bb4ea6a2e2ab4dbd1b4d648d793cc49a')
    assert result==before['state']['trials']['AER-TRACKING-COST-30']['outcome']['finding']
    assert result['candidate_full_return'] is None and not result['full_candidate_replay_allowed']
    qualified_manifest=read_json(s.resolve('1e952bec51f35979e9d525262dbda4c8bf77d3c49fbebd428108345ee64ea0b3'))
    qualified_ref=qualified_manifest['files']['input-qualification.json']
    raw=s.resolve(qualified_ref['sha256']).read_bytes();(OUT/'energy-input-qualification.json').write_bytes(raw)
    qualified=json.loads(raw);assert qualified['source_ready_for_development']
    assert file_hash(ROOT/'tools/aer_development_evaluation.py')=='3039fe1e1ff62d7c97ef46eb2082db8b6ce42d84c8f453c706725ca19df8fd46'
    summaries=[];bundles=[];verified={};all_docs=set();all_raw=set()
    def verify_bundle(folder,ref):
        manifest=read_json(s.resolve(ref['sha256']))
        for name,obj in manifest['files'].items():
            assert file_hash(folder/name)==obj['sha256'] and (folder/name).stat().st_size==obj['byte_size']
            if obj['sha256'] not in verified:
                assert s.resolve(obj['sha256']).stat().st_size==obj['byte_size'];verified[obj['sha256']]=obj['byte_size']
        return len(manifest['files'])
    for version in (47,48,49,50):
        folder=ROOT/f'artifacts/aer-history-v{version}';review=read_json(folder/'exact-review.json')
        assert read_json(folder/'lane-before.json')==before
        if version==47:
            ref={'path':str(folder/'artifact_bundle.json'),'sha256':'743418d83e4b95ec58cf9578e7ba599613435da15120673335aadffdee3b43f2'}
        else:
            assert not (folder/'artifact_bundle.json').exists();ref=s.freeze_tree(folder)
        members=verify_bundle(folder,ref);bundles.append(ref)
        all_docs.update(x['sha256'] for x in review['documents']);all_raw.update(x['sha256'] for x in review['documents'] if x['raw_verified'])
        summaries.append({'version':version,'queries':len(review['searches']),'exact_documents':review['unique_hashes'],
                          'raw_verified':review['raw_verified'],'raw_gaps':review['raw_gaps'],
                          'continuous_trials':len(review['continuous']),
                          'truncated_queries':[x['query'] for x in review['searches'] if x['truncated']],
                          'external_gap_count_per_query':sorted({len(x['external_scan']['skipped_documents']) for x in review['searches']}),
                          'bundle_members':members,'ref':ref})
        print(json.dumps({'history':version,'members':members,'bundle_sha256':ref['sha256']},ensure_ascii=False),flush=True)
    assert sum(x['queries'] for x in summaries)==31 and l.status()==before
    for name in PROJECT:
        raw=(ROOT/name).read_bytes();text=raw.decode('utf-8-sig');assert '\ufffd' not in text and '\x00' not in text
        if name.endswith('.py'):ast.parse(text)
        dest=OUT/'project'/name;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes(raw)
    subprocess.run(['git','diff','--check'],cwd=ROOT,check=True,capture_output=True)
    body={'schema':1,'lane':'adaptive_etf_rotation','category':'administrative_history_review',
          'prior_ledger_sha256':PRIOR,'git_parent':PARENT,'queries':31,'history':summaries,
          'unique_legacy_documents':len(all_docs),'unique_verified_legacy_originals':len(all_raw),
          'supplemental_seed_originals':5,'native_accounts_read_without_replay':6,'native_tables_read':42,
          'exact_native_table_comparisons':24,'native_target_retention':0,'native_fee_saving_cny':0,
          'new_plans':0,'new_attempts':0,'new_market_requests':0,'new_candidate_accounts':0,
          'candidate_full_return':None,'A211_selected':False,'energy_conditional_core_retained':True,
          'finding':'I77-D01 synthetic execution seed failed I78 target reconstruction. A197 already tested native covariance-vs-diagonal tracking cost and retained no old target in 609 days. Preserve both original reporting failures and source/proxy/clock limits; no adjacent variant or energy-proxy substitution is selected.',
          'limits':['Bounded lexical retrieval is not global semantic novelty. minimum_commission and rebalance both truncate at 50.',
                    'Each external scan retains 10 unavailable documents; raw gaps and representative-only alias reopening remain explicit.',
                    'Value-only occurrence extraction can be empty for dictionary-key or direction-memory-query matches; A197 was reopened from the actual center despite empty excerpts.',
                    'I78 uses lagged close-return/proportional-cost proxies. The old A197 accounts use their actual frozen one-day delay for both fee levels; they are not a certification of the later evaluator stress-delay or current source identity.',
                    'Six old accounts and 42 tables were verified, not recomputed. First vintages, opening depth, future confirmation and deployment remain unqualified.'],
          'next_action':NEXT,'history_readback_unique_objects':len(verified),'history_readback_bytes':sum(verified.values())}
    write_json(OUT/'review.json',body);bundle=s.freeze_tree(OUT);verify_bundle(OUT,bundle)
    body['review_bundle']=bundle
    revision=s.seed('history_review',KEY,body);assert s.get('history_review',KEY)==(body,revision)
    l.decide({'mode':'broad_search','reason':body['finding'],'next_action':NEXT,
              'history_review':{'kind':'history_review','key':KEY,'revision':revision},'evidence_refs':[bundle,*bundles]})
    after=l.status();a=deepcopy(before['state']);b=deepcopy(after['state'])
    for key in ['mode','next_reason','next_action','resume_condition','notifications']:
        a.pop(key,None);b.pop(key,None)
    assert a==b,'Administrative review changed research state'
    final_handoff=l.handoff(compact=True)
    report={'schema':1,'history_review_revision':revision,'ledger_sha256':after['sha256'],'central_body':body,
            'prior_trials_budgets_exposures_versions_confirmations_unchanged':True,
            'next_round':final_handoff['next_round'],'pending_trials':final_handoff['pending_trials'],
            'budget_remaining':final_handoff['budget_remaining']}
    write_json(ROOT/REPORT,report);obj=s.stage_object(ROOT/REPORT);obj['sources']=['quant-research:'+REPORT];s.register_objects([obj])
    assert read_json(s.resolve(obj['sha256']))==report
    print(json.dumps({'review_ref':bundle,'history_review_revision':revision,'ledger_sha256':after['sha256'],
                      'unique_legacy_documents':len(all_docs),'unique_verified_legacy_originals':len(all_raw),
                      'remaining_budget':report['budget_remaining'],'new_accounts':0},ensure_ascii=False))

if __name__=='__main__':main()
