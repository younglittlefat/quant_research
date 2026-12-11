"""Recover missing byte identities from archived values and original field order.

No old module is imported or executed; AST is used solely to read literal keys.
Every output must match its already registered historical SHA in full.
"""
import ast
import json
from pathlib import Path
import pandas as pd
from quant_research.adapters.storage import read_json, write_json, file_hash
from probe import ART
from recover import OLD, digest, variants


def main():
    catalog = read_json(ART / 'exact-catalog.json')['items']; output = []
    for row in catalog:
        item = row['original']; run = item['run_id']
        if run not in [
            '20260625_adaptive_etf_rotation_iter104_pit_stress_source_rebuild_batch',
            '20260618_equity_market_neutral_iter10_research_retrospective',
            '20260618_equity_market_neutral_iter11_research_retrospective',
        ]:
            continue
        emn = 'equity_market_neutral' in run
        name = 'mechanism_cards.json' if emn else 'strategy_contracts.json'
        d = next(d for d in row['documents'] if d['logical_name'] == name)
        source = d['content_json_bytes']; raw = Path(source['path']).read_bytes()
        assert digest(raw) == source['sha256'] == d['sha256']
        body = json.loads(raw)
        if emn:
            iteration = 10 if '_iter10_' in run else 11
            script = OLD / f'scripts/research/equity_market_neutral/retrospective/equity_market_neutral_iter{iteration}_research_retrospective.py'
            tree = ast.parse(script.read_text(encoding='utf-8-sig'))
            function = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == 'build_mechanism_cards')
            candidate = next(n for n in ast.walk(function) if isinstance(n, ast.Dict) and all(isinstance(k, ast.Constant) for k in n.keys) and 'method_id' in [k.value for k in n.keys])
            order = [k.value for k in candidate.keys]
            assert all(set(record) == set(order) for record in body)
            serialized = pd.DataFrame(body, columns=order).to_csv(index=False, lineterminator='\n').encode('utf-8')
            outname = 'mechanism_cards.csv'
            conversion = 'archived JSON values to CSV in literal original build_mechanism_cards column order; no computed values'
        else:
            script = OLD / 'scripts/research/adaptive_etf_rotation/adaptive_etf_rotation_iter104_pit_stress_source_rebuild_utils_contracts.py'
            tree = ast.parse(script.read_text(encoding='utf-8-sig'))
            cls = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == 'Iter104Spec')
            order = [n.target.id for n in cls.body if isinstance(n, ast.AnnAssign)]
            assert all(set(record) == set(order) for record in body['contracts'])
            restored = {'iteration': body['iteration'], 'contracts': [{key: record[key] for key in order} for record in body['contracts']]}
            serialized = json.dumps(restored, ensure_ascii=False, indent=2).encode('utf-8')
            outname = 'strategy_contracts.json'
            conversion = 'archived JSON values in literal Iter104Spec definition order, original top-level iteration/contracts order, original indent=2'
        code_target = ART / 'serialization-sources' / script.name
        code_target.parent.mkdir(parents=True, exist_ok=True); code_target.write_bytes(script.read_bytes())
        checks = []; match = None
        for operation, candidate in variants(serialized):
            sha = digest(candidate); checks.append({'operation': operation, 'sha256': sha, 'byte_size': len(candidate), 'matches_original': sha == item['sha256']})
            if sha == item['sha256']:
                match = candidate
        record = {'original': item, 'source_document': name, 'source': source, 'code_source_path': str(script), 'code_sha256': file_hash(script),
                  'archived_code_path': str(code_target), 'column_or_key_order': order, 'conversion': conversion, 'checks': checks}
        if match is not None:
            path = ART / 'recovered' / run / outname; path.parent.mkdir(parents=True, exist_ok=True); path.write_bytes(match)
            record.update(status='recovered_exact_sha_local_pending_registration', recovered_path=str(path), recovered_byte_size=len(match))
        else:
            record['status'] = 'serialization_did_not_match_original_sha'
        output.append(record)
        print(run, record['status'], checks)
    write_json(ART / 'serialization-probe.json', output)


if __name__ == '__main__':
    main()
