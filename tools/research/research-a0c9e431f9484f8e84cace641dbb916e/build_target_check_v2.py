from pathlib import Path
source = Path(__file__).with_name('target_check.py')
target = Path(__file__).with_name('target_check_v2.py')
s = source.read_text(encoding='utf-8')
old = "        require(changes['no_trend'] > 0 and changes['parent7'] > 0, 'candidate is degenerate against necessary references')"
new = """        if model == 'breadth_gate':
            require(changes['no_trend'] == 0, 'breadth same-budget control should degenerate algebraically')
            require(changes['simple'] > 0 and changes['parent7'] > 0,
                    'breadth gate must differ from frozen no-gate simple and parent')
        else:
            require(changes['no_trend'] > 0 and changes['parent7'] > 0,
                    'selection candidate is degenerate against necessary references')"""
assert old in s
s = s.replace(old, new)
old_record = "'before_new_accounts':True,'checks':checks,'changed_coordinates':changes,"
new_record = "'before_new_accounts':True,'checks':checks,'changed_coordinates':changes,'no_trend_degenerate_by_design':model=='breadth_gate',"
assert old_record in s
s = s.replace(old_record, new_record)
target.write_text(s, encoding='utf-8')
print(target)