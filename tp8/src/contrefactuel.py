import json
from pathlib import Path
import numpy as np
from xai_commun import m, CAS
p = lambda d: m.predict_proba(d)[0, 1]
result = {'reel': {'probabilite': float(p(CAS))}}
print('situation reelle       : P =', round(p(CAS), 3))
c = CAS.copy(); c['nuit'] = 0
print('meme paiement de jour  : P =', round(p(c), 3))
result['jour'] = {'nuit': 0, 'probabilite': float(p(c))}
c = CAS.copy()
for v in np.arange(1800, 0, -10):                       # on baisse le montant pas a pas
    c['montant'] = v
    if p(c) < 0.5:
        result['montant'] = {'montant': int(v), 'probabilite': float(p(c))}
        print(f'montant <= {v} MAD     : P =', round(p(c), 3)); break
c = CAS.copy()
for a in range(30, 121):                                # on augmente l'anciennete
    c['anciennete'] = a
    if p(c) < 0.5:
        result['anciennete'] = {'anciennete': a, 'probabilite': float(p(c))}
        print(f'anciennete >= {a} mois  : P =', round(p(c), 3)); break
Path('reports/contrefactuels.json').write_text(json.dumps(result, indent=2))
