import numpy as np
import pandas as pd
import pytest
from src.common import FEATURES
from src.prepare import prepare_features, target, validate_raw
from src.evaluate import quality_gate

@pytest.fixture
def raw():
    return pd.DataFrame({'CODE':['a','b','c'], 'NOM':['A','B','C'], 'DCI1':['M','M','N'],
      'DOSAGE1':[None,'COMPOSE',2.5], 'UNITE_DOSAGE1':['MG']*3,
      'FORME':['SOLUTION INJECTABLE','COMPRIME PELLICULE','GELULE'],
      'PRESENTATION':['boite']*3, 'PPV':[10,20,30], 'PH':[5,10,15], 'PRIX_BR':[7,20,0],
      'PRINCEPS_GENERIQUE':['P','G','P'], 'TAUX_REMBOURSEMENT':['0%','70%','0%']})

def test_variables_exactes_et_preparation(raw):
    x = prepare_features(raw)
    assert list(x.columns) == FEATURES
    assert x['nb_meme_dci'].tolist() == [2,2,1]
    assert x['dosage'].tolist() == [0,0,2.5]
    assert x['ecart_br'].tolist() == [3,0,30]
    assert x['generique'].tolist() == [0,1,0]
    assert x['injectable'].tolist() == [1,0,0]
    assert x['comprime'].tolist() == [0,1,0]

def test_cible_ne_modifie_aucune_variable(raw):
    changed = raw.copy()
    changed['TAUX_REMBOURSEMENT'] = ['70%','0%','70%']
    pd.testing.assert_frame_equal(prepare_features(raw), prepare_features(changed))
    assert target(raw).tolist() == [1,0,1]

def test_dci_inconnue_au_service(raw):
    assert prepare_features(raw.iloc[[2]], {'M':2})['nb_meme_dci'].item() == 1

def test_absence_ppv_refusee(raw):
    with pytest.raises(ValueError, match='PPV'):
        validate_raw(raw.drop(columns='PPV'))

def test_prix_invalide_refuse(raw):
    raw.loc[0,'PPV'] = -1
    with pytest.raises(ValueError, match='PPV'):
        validate_raw(raw)

def test_regle_qualite_lue_dans_configuration():
    with pytest.raises(ValueError, match='Aucun enregistrement'):
        quality_gate({'f1':0.1})
    assert quality_gate({'f1':1.0})
