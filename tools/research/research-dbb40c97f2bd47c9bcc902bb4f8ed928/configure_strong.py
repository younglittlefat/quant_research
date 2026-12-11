from pathlib import Path
root=Path.cwd().resolve()
old=root/'tools/research/research-d3d9395c5cd140eb8cfba68941b49a0e/strong_reference.py'
new=root/'tools/research/research-dbb40c97f2bd47c9bcc902bb4f8ed928/strong_reference.py'
s=old.read_text(encoding='utf-8-sig')
s=s.replace("RUN = 'research-d3d9395c5cd140eb8cfba68941b49a0e'", "RUN = 'research-dbb40c97f2bd47c9bcc902bb4f8ed928'")
a=s.index('OLD = {');b=s.index('\nledger =',a)
s=s[:a]+'''OLD = {
    'AER244-01': ('research-d3d9395c5cd140eb8cfba68941b49a0e', 'AER243-02', 'information'),
    'AER244-02': ('research-d3d9395c5cd140eb8cfba68941b49a0e', 'AER243-05', 'information'),
    'AER244-05': ('research-d3d9395c5cd140eb8cfba68941b49a0e', 'AER243-07', 'information'),
}
''' + s[b:]
s=s.replace('Two previously computed','Three previously computed').replace("'old_role_accounts': 6", "'old_role_accounts': 9")
new.write_text(s,encoding='utf-8',newline='\n')
print('strong references configured')
