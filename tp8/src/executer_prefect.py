"""Verifier l'acceptation et le refus attendus, et conserver les identifiants."""
import json
import os
from pathlib import Path
from flow_xai import controle

root=Path(__file__).resolve().parents[1]
os.chdir(root)
rows=[]
for case,model,data,expected in [
    ('Foret sans fuite','models/model.pkl','data/transactions.csv','COMPLETED'),
    ('Foret avec fuite','models/model_fuite.pkl','data/transactions_fuite.csv','FAILED')]:
    state=controle(model,data,return_state=True)
    actual=state.type.value
    row=dict(cas=case,etat=actual,id=str(state.state_details.flow_run_id))
    rows.append(row)
    (root/'reports/prefect_runs.json').write_text(json.dumps(rows,indent=2))
    print(row,flush=True)
    assert actual==expected, f'{case}: {actual}, attendu {expected}'
print('Les deux resultats Prefect attendus sont verifies.')
