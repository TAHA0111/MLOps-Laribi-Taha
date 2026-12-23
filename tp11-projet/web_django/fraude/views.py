import math
import requests
from django.conf import settings
from django.shortcuts import render
from .forms import TransactionForm
from .models import Verification

BENALI = {"montant": 1800, "anciennete": 30, "freq_24h": 4, "nuit": True}

def verifier(request):
    form = TransactionForm(request.POST if request.method == "POST" else None, initial=BENALI)
    resultat = erreur = None
    if request.method == "POST" and form.is_valid():
        donnees = dict(form.cleaned_data, nuit=int(form.cleaned_data["nuit"]))
        try:
            r = requests.post(settings.API_URL, json=donnees, timeout=5,
                              headers={"X-API-Key": settings.API_KEY})
            r.raise_for_status()
            p = r.json()
            if (type(p.get("fraude")) is not bool or type(p.get("probabilite")) not in (int, float)
                    or not math.isfinite(p["probabilite"]) or not 0 <= p["probabilite"] <= 1
                    or not isinstance(p.get("id_requete"), str) or not 1 <= len(p["id_requete"]) <= 16
                    or not isinstance(p.get("version_modele"), str) or not 1 <= len(p["version_modele"]) <= 32):
                raise ValueError("Contrat de reponse invalide")
            Verification.objects.create(**donnees, **p)
            resultat = p
        except (requests.RequestException, ValueError, TypeError, AttributeError):
            erreur = "Service de prediction indisponible, reessayez plus tard."
    return render(request, "fraude/verifier.html", {"form": form, "resultat": resultat, "erreur": erreur})
