"""Check each additional annual source clock on the actual 60-session grid."""
from pathlib import Path
import json
import pandas as pd

ROOT=Path(__file__).resolve().parents[3]
OUT=ROOT/'artifacts/research-sessions/research-1794955741af479ebd122f6c96d10f39'
g=pd.read_parquet(OUT/'source-frame-v2.parquet')
days=pd.DatetimeIndex(sorted(g.formation_date.unique()))[::12]
f=g[g.formation_date.isin(days)].copy()
clocks={}
for name,col in [('income','prior57_income_detail_visible'),('balance','prior57_balance_detail_visible'),('indicator','prior57_indicator_visible')]:
    valid=f[col].notna()
    clocks[name]={'nonnull':int(valid.sum()),
        'after_current_available_at':int((valid&f[col].gt(f.available_at)).sum()),
        'after_formation':int((valid&f[col].gt(f.formation_date)).sum()),
        'max_days_before_formation':int((f.formation_date-f[col]).dt.days[valid].max())}
year={}
for name,col in [('income','prior57_income_detail_fiscal_end'),('balance','prior57_balance_detail_fiscal_end'),('indicator','prior57_indicator_fiscal_end')]:
    non=f[col].notna()
    year[name]={'nonnull':int(non.sum()),'wrong_previous_fiscal_year':int((non&f[col].ne(f.end_date-pd.DateOffset(years=1))).sum())}
record={'kind':'source_timing_only','source_frame_sha256':'49426ce33ef81e56af9102289c8854fe579dc2b8d37773b04c5293922165c66c',
 'target_generation_called':False,'returns_observed':False,'decision_days':[str(x.date()) for x in days],
 'rows':len(f),'prior_source_clocks':clocks,'prior_fiscal_year':year,
 'interpretation':'Some prior reports became visible after the current-report available_at; each is used only when its own visible date is not later than the formation day.'}
path=OUT/'source-timing-supplement.json';assert not path.exists()
path.write_text(json.dumps(record,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps({'rows':len(f),'clocks':clocks,'fiscal_year':year},ensure_ascii=False))
