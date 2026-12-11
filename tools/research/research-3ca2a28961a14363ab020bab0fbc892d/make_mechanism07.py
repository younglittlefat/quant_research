from pathlib import Path
ROOT=Path.cwd();RUN='research-3ca2a28961a14363ab020bab0fbc892d';CODE=ROOT/'tools/research'/RUN
s=(CODE/'mechanism_audit.py').read_text(encoding='utf-8');old="d=read_json(ART/'active-designs.json')['definitions'][int(sys.argv[1])-1]";new="d={'item_id':'AER226-07'}";assert s.count(old)==1
(CODE/'mechanism_audit07.py').write_text(s.replace(old,new).replace("if __name__=='__main__'", "if __name__=='__main__'"),encoding='utf-8')
