from common import *
s=(CODE/'review.py').read_text(encoding='utf8').replace("report/'analysis.json'","report/'analysis-detailed.json'");s=s.replace("refs.append(session.reference(ROOT/'tools/research'/RUN/'analyze.py'))", "refs.append(session.reference(ROOT/'tools/research'/RUN/'analyze.py'));refs += [session.reference(ROOT/'tools/research'/RUN/'enhance_analysis.py'),session.reference(Path(__file__)),session.reference(report/'analysis-detailed.json')]")
(CODE/'review_detailed.py').write_text(s,encoding='utf8',newline='\n')
