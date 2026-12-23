"""Compte local pour les captures ; identifiants dans un fichier ignore par Git."""
import json
import os
import secrets
import sys
from pathlib import Path

racine = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(racine / 'web_django'))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'banque.settings')
import django
django.setup()
from django.contrib.auth import get_user_model

fichier = racine / 'admin-local.txt'
compte = json.loads(fichier.read_text()) if fichier.exists() else {'username': 'prof', 'password': secrets.token_urlsafe(18)}
u, _ = get_user_model().objects.get_or_create(username=compte['username'])
u.is_staff = u.is_superuser = True
u.set_password(compte['password'])
u.save()
fichier.write_text(json.dumps(compte, indent=2), encoding='utf-8')
print('Compte administrateur local pret ; identifiants dans admin-local.txt (ignore par Git).')
