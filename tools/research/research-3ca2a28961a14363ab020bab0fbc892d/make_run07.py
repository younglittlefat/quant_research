from pathlib import Path
ROOT=Path.cwd();RUN='research-3ca2a28961a14363ab020bab0fbc892d';CODE=ROOT/'tools/research'/RUN
s=(CODE/'runner.py').read_text(encoding='utf-8');old="d=read_json(ART/'active-designs.json')['definitions'][int(index)-1]";new="d={'item_id':'AER226-07','trial_id':'AER226-GOLD_BOND_RELATIVE_MOMENTUM-DEVELOPMENT'}"
assert s.count(old)==1;s=s.replace(old,new);s=s.replace("if __name__=='__main__':main(sys.argv[1])","if __name__=='__main__':main(1)")
(CODE/'run07.py').write_text(s,encoding='utf-8')
