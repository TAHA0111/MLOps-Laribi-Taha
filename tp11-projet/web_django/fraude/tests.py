from unittest.mock import Mock, patch
import requests
from django.test import TestCase
from .models import Verification

BENALI = {"montant": 1800, "anciennete": 30, "freq_24h": 4, "nuit": 'on'}
REPONSE = {"fraude": True, "probabilite": 0.8899, "version_modele": '1.0.0', "id_requete": 'test1234'}

class VerificationTests(TestCase):
    @patch('fraude.views.requests.post')
    def test_benali_historique(self, post):
        post.return_value = Mock(json=lambda: REPONSE, raise_for_status=lambda: None)
        r = self.client.post('/', BENALI)
        self.assertContains(r, '0,8899')
        self.assertContains(r, 'test1234')
        self.assertEqual(Verification.objects.get().id_requete, 'test1234')
        self.assertEqual(post.call_args.kwargs['timeout'], 5)
        self.assertEqual(post.call_args.kwargs['json']['nuit'], 1)

    @patch('fraude.views.requests.post')
    def test_invalides_sans_appel(self, post):
        for valeurs in ({**BENALI, 'montant': -5}, {**BENALI, 'anciennete': 1.5}, {}):
            self.assertEqual(self.client.post('/', valeurs).status_code, 200)
        post.assert_not_called()
        self.assertEqual(Verification.objects.count(), 0)

    @patch('fraude.views.requests.post', side_effect=requests.ConnectionError())
    def test_api_arretee(self, post):
        self.assertContains(self.client.post('/', BENALI), 'Service de prediction indisponible')
        self.assertEqual(Verification.objects.count(), 0)

    @patch('fraude.views.requests.post')
    def test_reponse_invalide(self, post):
        post.return_value = Mock(json=lambda: {**REPONSE, 'probabilite': 2}, raise_for_status=lambda: None)
        self.assertContains(self.client.post('/', BENALI), 'Service de prediction indisponible')
        self.assertEqual(Verification.objects.count(), 0)

    def test_csrf(self):
        from django.test import Client
        self.assertEqual(Client(enforce_csrf_checks=True).post('/', BENALI).status_code, 403)
