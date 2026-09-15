"""Read existing Base fee components and linked old contracts; no strategy replay."""
from pathlib import Path
import json
import shutil
import numpy as np
import pandas as pd
from aer_rebalance_friction_history import ROOT, OUT, BEFORE, ref
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json, write_json, file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.core.experiment import EvidenceError, canonical_hash
from quant_research.markets.execution_policy import ExecutionPolicyConfig


def main():
    s = CentralStore(); l = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT)
    before = l.status(); assert before == read_json(OUT/'lane-before.json') and before['sha256'] == BEFORE
    d = OUT/'actual-cost-inventory'; assert not d.exists(); d.mkdir()
    source = before['state']['trials']['AER-HOUSEHOLD-MIX-DEVELOPMENT-151']['outcome']['evidence_refs'][0]
    m = read_json(s.resolve(source['sha256']))['files']; proofs = []
    def copy_member(name):
        item = m[name]; p = d/name; p.parent.mkdir(parents=True, exist_ok=True); p.write_bytes(s.resolve(item['sha256']).read_bytes())
        assert file_hash(p) == item['sha256']; proofs.append({'member': name, 'ref': item, 'destination': p.relative_to(OUT).as_posix()}); return p
    accounts = read_json(copy_member('accounts.json')); copied_code = {}
    for name in ['src/quant_research/markets/execution_policy.py', 'src/quant_research/markets/etf_account.py', 'src/quant_research/lanes/aer_deployed.py']:
        p = d/'current-code'/name; p.parent.mkdir(parents=True, exist_ok=True); shutil.copyfile(ROOT/name, p); copied_code[name] = ref(p)
    policy = ExecutionPolicyConfig().to_dict(); rows = []
    for variant, bps in [('normal', 5), ('cost', 20)]:
        a = accounts['deployed:'+variant]; prefix = 'run/accounts/'+a['account_id']+'/'
        am = read_json(copy_member(prefix+'manifest.json')); assert am['identity'] == a['identity'] and canonical_hash(a['identity']) == a['account_id']
        assert a['identity']['delay'] == 1 and a['identity']['initial_cash'] == 50000
        for name, item in copied_code.items():
            assert a['identity']['computation_files'][name.removeprefix('src/quant_research/')] == item['sha256']
        order = pd.read_parquet(copy_member(prefix+'order_ledger.parquet')); daily = pd.read_parquet(copy_member(prefix+'daily_equity.parquet'))
        assert len(daily) == 609 and order.cost_bps.eq(bps).all()
        active = order.filled_shares.ne(0); notional = order.filled_shares.abs()*order.execution_price
        proportional = np.where(active, notional*.0003, 0.)
        premium = np.where(active, np.maximum(5.-notional*.0003, 0.), 0.)
        slippage = np.where(active, notional*(bps-3)/10000, 0.)
        fee_error = float(np.abs(proportional+premium+slippage-order.commission_cny).max()); assert fee_error < 1e-6
        assert abs(float(order.commission_cny.sum())-float(daily.commission_cny.sum())) < 1e-7
        values = {'proportional_brokerage_cny': float(proportional.sum()), 'minimum_fee_premium_cny': float(premium.sum()),
            'contractual_slippage_cny': float(slippage.sum()), 'recorded_total_cost_cny': float(order.commission_cny.sum())}
        rows.append({'variant': variant, 'account_id': a['account_id'], 'formation_sessions': 609, 'filled_orders': int(active.sum()),
            'orders_with_minimum_fee_premium': int((premium > 0).sum()), 'recorded_policy_deferred_reasons': order.loc[order.reason.str.startswith('policy_'), 'reason'].value_counts().to_dict(),
            'all_order_reasons': order.reason.value_counts().to_dict(), 'maximum_fee_reconstruction_error_cny': fee_error,
            'notional_cny': float(notional[active].sum()), **values,
            'minimum_fee_premium_annualized_initial_capital_ratio': values['minimum_fee_premium_cny']/50000*252/609,
            'cost_ratio_scope': 'Simple annualized cost/initialcapital descriptive ratio; not a compounded-return bound or savings forecast. Avoiding trades changes exposure,prices,fees andfuturecash.'})
    write_json(d/'inventory.json', {'source151_ref': source, 'actual_existing_execution_policy': policy,
        'policy_source': 'ArchivedDeployedETF.replay passes no override; replay_account uses ExecutionPolicyConfig.from_mapping(None). Actual account computation hashes match captured current code.',
        'code_refs': copied_code, 'account_refs': proofs, 'accounts': rows, 'new_accounts': 0, 'new_provider_requests': 0,
        'candidate_designed': False, 'production_policy_changed': False})
    inventory = read_json(OUT/'iter77-linked-document-inventory.json'); selected = ['summary.json', 'agent_review.md', 'artifact_paths/method_results', 'artifact_paths/source_gate']
    listed = {r['logical_name']: r['sha256'] for r in inventory['documents']}; assert set(selected) <= set(listed)
    linked = OUT/'iter77-linked'; linked.mkdir(); write_json(linked/'plan.json', {'run_id': inventory['run_id'], 'logical_names': selected,
        'max_original_bytes': 16*1024**2, 'purpose': 'Read exact observedformalrun definitions/source identity after retrospective linked its actual run. No invented run or candidate replay.'})
    entries = []; size = 0
    for i, name in enumerate(selected):
        with s.connection() as con, con.cursor() as cur:
            cur.execute('SELECT content_json,content_text,object_uri,sha256 FROM research_artifact_document WHERE run_id=%s AND logical_name=%s', (inventory['run_id'], name))
            row = cur.fetchone(); con.rollback()
        content, text, uri, sha = row; assert sha == listed[name]; body = json.loads(content) if content else text
        raw_verified = False; gap = None
        try:
            p = s.resolve(sha); raw = p.read_bytes(); size += len(raw); assert size <= 16*1024**2
            dest = linked/f'{i:02}-original.bin'; dest.write_bytes(raw); assert file_hash(dest) == sha; raw_verified = True
            if body is None:
                try: body = json.loads(raw.decode('utf-8-sig'))
                except json.JSONDecodeError: body = raw.decode('utf-8-sig')
        except EvidenceError as exc:
            assert 'object is not registered' in str(exc); gap = str(exc)
        write_json(linked/f'{i:02}-metadata.json', {'run_id': inventory['run_id'], 'logical_name': name, 'sha256': sha,
            'object_uri': uri, 'body': body, 'source': 'authoritative_MySQL_body', 'raw_original_verified': raw_verified, 'raw_gap': gap})
        entries.append({'index': i, 'logical_name': name, 'original_sha256': sha, 'raw_verified': raw_verified, 'body_available': body is not None})
    write_json(linked/'readback.json', {'records': entries, 'raw_original_bytes': size})
    (d/'inventory-code.py').write_bytes(Path(__file__).read_bytes()); assert l.status() == before
    print(json.dumps({'actual_cost_components': rows, 'linked_documents': entries}, ensure_ascii=False), flush=True)


if __name__ == '__main__': main()
