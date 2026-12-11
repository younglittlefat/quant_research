from pathlib import Path
root=Path.cwd();src=root/'tools/research/research-35e290c358854afeb6c91e2e318ff156';dst=root/'tools/research/research-fa91d164b6894a8398922c288d751f17'
for n in ('completed_log_readback.py','final_receipts_readback.py','archive_completion.py'):
 s=(src/n).read_text(encoding='utf8').replace("'round_number':251","'round_number':252").replace("'batch_round':'7/10'","'batch_round':'8/10'");(dst/n).write_text(s,encoding='utf8',newline='\n')
s=(src/'qa.py').read_text(encoding='utf8').replace("base4083ac767fc50d8f22d9c63ea3c16024df2f5bc4","base32b0070df74c1cb8f36b9077ff670c41de47b438");(dst/'scan_compile.py').write_text(s,encoding='utf8',newline='\n')
