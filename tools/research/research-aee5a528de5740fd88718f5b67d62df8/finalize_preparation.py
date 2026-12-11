from pathlib import Path
ROOT=Path.cwd().resolve();RUN='research-aee5a528de5740fd88718f5b67d62df8';CODE=ROOT/'tools/research'/RUN;REPORT=ROOT/'reports'/RUN
p=CODE/'finalize.py';text=p.read_text(encoding='utf-8')
text=text.replace("'source-check.json','history-readback.json','history-original-readback.json'","'frozen-extension.json','source-check.json','source-units-window.json','history-readback.json','history-original-readback.json','history-final.json','legacy-extraction-readback.json'")
text=text.replace('Frozen task evidence; original failed previews and terminology clarification remain; production and scientific gates unchanged.','Frozen task evidence; original zero-difference prefilter and appended title clarification retained; production and scientific gates unchanged.')
p.write_text(text,encoding='utf-8')
(REPORT/'title-clarification.md').write_text('# 追加计划标题说明\n\n冻结的plan-extension.md标题沿用了“五项收益前冻结机制”，这是标题转写错误；本文件不改写其原字节。追加冻结JSON实际只有AER224-06一项，原始01预筛无差异，活跃完整比较计划为06、02、03、04、05共五项。代码、目标、账户和候选计数按真实JSON与中央注册，不受标题影响。\n',encoding='utf-8')
