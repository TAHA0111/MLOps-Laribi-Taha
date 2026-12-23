"""Variante de mesure qui recharge le modele a chaque prediction."""

from api.application import creer_application

app = creer_application(recharger=True)
