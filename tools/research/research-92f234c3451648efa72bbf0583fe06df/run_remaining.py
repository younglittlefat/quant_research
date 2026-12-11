from pathlib import Path
import os,subprocess,sys
p=Path(__file__).resolve().parent
for k in ('OMP_NUM_THREADS','MKL_NUM_THREADS','OPENBLAS_NUM_THREADS','NUMEXPR_NUM_THREADS'):os.environ[k]='1'
for n in range(2,6):
    subprocess.run([sys.executable,str(p/'study_v3.py'),'execute','--limit',str(n)],check=True)
    subprocess.run([sys.executable,str(p/'review.py'),'--item',f'FIRE43-{n:02}'],check=True)
