from pathlib import Path
ROOT=Path(__file__).resolve().parents[3];RUN='research-b57aa1af112048ba8b0798143f370c4f';DEST=ROOT/'tools/research'/RUN
src=(ROOT/'tools/research/research-86d186bef13247ffa385a733c7843416/review_corrected.py').read_text(encoding='utf-8-sig')
src=src.replace('from study_corrected import','from study import').replace("'campaign-corrected", "'campaign").replace("'corrected-candidates'","'candidates'").replace('fire47_qualification','fire48_qualification').replace('FIRE47-02','FIRE48-01').replace('-corrected-review-order','-review-order')
src=src.replace("'controls_and_qualification':notes['controls']+", "'controls_and_qualification':notes['controls']+' 未运行独立功效评价器，不能把来源或目标数当功效；年度当前版本不是首发PIT。'+")
p=DEST/'review.py';assert not p.exists();p.write_text(src,encoding='utf-8')
print('new independent review code written; no old file touched')
