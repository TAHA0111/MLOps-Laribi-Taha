"""Point d'entree MLproject ; dvc repro reste le moteur du pipeline."""
import subprocess
import sys
if __name__ == '__main__':
    raise SystemExit(subprocess.call([sys.executable, '-m', 'dvc', 'repro']))
