from pathlib import Path
p = Path('D:/git/quant-research/src/quant_research/continuity/campaign_delivery.py')
data = p.read_bytes(); nl = b'\r\n' if b'\r\n' in data else b'\n'
old = b"                'target_directions', 'statistical_plan', 'research_policy', 'comparison_protocol'):"
new = b"                'target_directions', 'statistical_plan', 'comparison_protocol'):"
assert data.count(old) == 1; data = data.replace(old, new)
anchor = b"    require(old.get('comparison_protocol') == 'descriptive_comparison_v1', 'campaign repair needs native delivery protocol')"
addition = '''    # Economic policy stays frozen. These two fields are source-code references,
    # already permitted to change through code_files in a pre-account repair.
    # Preserve and verify both source versions instead of comparing their hashes
    # as though a hash were an economic rule. Unknown policy fields remain strict.
    implementation_refs = []
    old_policy, new_policy = old.get('research_policy'), new.get('research_policy')
    if old_policy != new_policy:
        require(isinstance(old_policy, dict) and isinstance(new_policy, dict),
                'campaign repair changes frozen economic definition', field='research_policy')
        code_keys = {'provider_ref', 'private_dependencies'}
        require({k:v for k,v in old_policy.items() if k not in code_keys} ==
                {k:v for k,v in new_policy.items() if k not in code_keys},
                'campaign repair changes frozen economic definition', field='research_policy')
        require({k for k in code_keys if k in old_policy} == {k for k in code_keys if k in new_policy},
                'campaign repair changes code reference declarations')
        for policy in (old_policy, new_policy):
            dependencies = policy.get('private_dependencies', [])
            require(isinstance(dependencies, list), 'campaign repair needs explicit code references')
            source_refs = ([policy['provider_ref']] if 'provider_ref' in policy else []) + dependencies
            for ref in source_refs:
                require(isinstance(ref, dict) and set(ref) == {'path', 'sha256'} and
                        isinstance(ref['path'], str) and Path(ref['path']).suffix == '.py',
                        'campaign repair needs explicit Python source references')
                verify_ref(ref, workspace)
                if ref not in implementation_refs: implementation_refs.append(ref)
'''.encode().replace(b'\n',nl)
assert data.count(anchor)==1; data=data.replace(anchor,addition+anchor)
old=b"    refs = [old_ref, new_ref, row['failure_ref'], row['unexecuted_ref']]"
assert data.count(old)==1;data=data.replace(old,old+b' + implementation_refs')
p.write_bytes(data)
