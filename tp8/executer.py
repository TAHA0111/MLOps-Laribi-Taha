"""Executer les etapes du TP et conserver leurs vraies sorties."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parent
os.chdir(ROOT)
parser = argparse.ArgumentParser()
parser.add_argument('--scripts', nargs='*')
args = parser.parse_args()
scripts = args.scripts or ['preparer', 'xai_importance', 'xai_pdp', 'xai_local', 'xai_global',
                          'xai_lime', 'contrefactuel', 'fuite', 'lisibles', 'ebm_monotonie', 'equite']
env = dict(os.environ, PYTHONIOENCODING='utf-8', MPLBACKEND='Agg', OMP_NUM_THREADS='4',
           OPENBLAS_NUM_THREADS='4', MKL_NUM_THREADS='4', MLFLOW_DISABLE_AGENT_HINT='1')
summary = {}
for name in scripts:
    print('EXECUTION', name, flush=True)
    start = time.time()
    with (ROOT/'logs'/f'{name}.log').open('w', encoding='utf-8') as log:
        result = subprocess.run([sys.executable, '-u', str(ROOT/'src'/f'{name}.py')],
                                stdout=log, stderr=subprocess.STDOUT, env=env, cwd=ROOT)
    summary[name] = dict(returncode=result.returncode, seconds=round(time.time()-start, 1))
    print(name, summary[name], flush=True)
    (ROOT/'reports'/'execution.json').write_text(json.dumps(summary, indent=2), encoding='utf-8')
    if result.returncode:
        print((ROOT/'logs'/f'{name}.log').read_text(encoding='utf-8')[-4000:])
        sys.exit(result.returncode)
