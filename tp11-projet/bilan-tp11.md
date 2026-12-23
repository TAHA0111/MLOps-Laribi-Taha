# TP11 - Bilan

Etudiant : Laribi Taha. Date : 2 decembre 2026.
Parcours : React Native / Expo. Appareil : Chrome, viewport mobile 390 x 844.
API utilisee pour les captures : conteneur Docker `fraude-tp11`, image `fraude-api:tp11`.
Le modele est celui du TP10, non reentraine.

## Contrat (etape 3)

| Champ envoye | Type | Bornes |
|---|---|---|
| montant | nombre fini | strictement > 0 et <= 1 000 000 MAD |
| anciennete | entier | 0 a 600 mois |
| freq_24h | entier | 0 a 500 operations |
| nuit | entier | 0 ou 1 |

| Champ renvoye | Type | Sens |
|---|---|---|
| fraude | booleen | vrai si probabilite non arrondie > 0,5 |
| probabilite | nombre | probabilite arrondie a quatre decimales |
| version_modele | chaine | 1.0.0 |
| id_requete | chaine | reference de huit caracteres hexadecimaux |

Codes : 200 succes ; 401 cle absente/invalide ; 422 donnees invalides ;
429 limite depassee. POST /v1/predict avec X-API-Key et Content-Type JSON.
Champs inconnus refuses. Formulaire Django : montant minimal 0,01 MAD.

Adresse du poste au test : Wi-Fi **172.20.10.2**, /health repond 200 depuis le LAN.
Navigateur et serveurs web : localhost:8000. Emulateur Android : 10.0.2.2:8000.
Telephone : IP Wi-Fi du poste:8000, meme reseau. Preuve : logs/adresse-lan.txt.

## Flask et Django (etapes 4 a 9)

| Test | Flask v1 | Flask v2 | Django |
|---|---|---|---|
| Mme Benali | fraude, 0.8899 | fraude, 0.8899 | fraude, 0.8899, historique |
| montant = -5 | accepte, 0.0011 | refuse avant prediction | refuse sans appel API |
| montant = abc | message de saisie | message de saisie | erreur formulaire |
| API arretee | fonctionne | fonctionne, 0.8899 | service indisponible |

Deux autres dossiers Django : (250, 84, 1, jour) -> 0.0 ;
(12000, 2, 15, nuit) -> 1.0. L'administration contient trois verifications
apres ces trois dossiers valides ; le test -5 n'ajoute aucune ligne.
Le test automatise Django confirme que les entrees invalides n'appellent pas l'API.
Les captures de l'administration montrent la reference et les valeurs conservees.

## Couche service, cinq situations (etape 12)

Les essais Node contactent reellement le conteneur et le serveur muet ;
chaque resultat est controle par une assertion. Voir logs/service-cinq-cas.txt.

| Situation | Message / resultat mesure |
|---|---|
| Benali | fraude=true, probabilite=0.8899, version et reference |
| montant=-5 | Donnees saisies invalides. |
| mauvaise cle | Application non autorisee. |
| port ferme 8999 | Pas de connexion au service. |
| serveur muet 8998 | Le service ne repond pas, reessayez. (environ 3 s) |

## Plan de tests (etape 17)

| # | Test | Obtenu | Capture dans captures/ |
|---|---|---|---|
| 1 | Benali mobile | fraude, 0.8899, version et reference | mobile-3-resultat.png |
| 2 | montant=-5 | Donnees saisies invalides. | mobile-4-erreur.png |
| 3 | mauvaise cle | Application non autorisee. | mobile-mauvaise-cle.png |
| 4 | conteneur arrete | Pas de connexion au service. ; Django indisponible | mobile-api-arretee.png ; django-api-arretee.png |
| 5 | API muette | Le service ne repond pas, reessayez. apres 8 s | mobile-api-muette.png |
| 6 | sans CORS | Pas de connexion au service. ; Chrome bloque OPTIONS | mobile-sans-cors.png ; cors-console.png |
| 7 | Django montant=-5 | erreur formulaire, aucune prediction | django-negatif.png |
| 8 | mode avion telephone | Non applicable : parcours navigateur, aucun telephone utilise | sans objet |

Le test 4 arrete reellement le conteneur. Le test 6 lance temporairement un
second conteneur sans ORIGINES_WEB, puis restaure le conteneur normal.
Pour la mauvaise cle, l'automatisation remplace seulement l'en-tete sortant
de la requete du navigateur ; pour le serveur muet, elle redirige la requete
vers le vrai port 8998. Aucun message d'erreur n'est simule dans l'ecran.
Le chargement est capture en retardant la livraison d'une vraie reponse de
1,5 s ; le resultat provient du modele execute dans le conteneur.
Les quatre etats sont dans mobile-1-attente.png a mobile-4-erreur.png.

## Conteneur et trace (etapes 15 et 16)

Reference application : **a0e57629**. Reference Django : **6fc15b0e**.
Les deux references sont presentes dans logs/conteneur.txt et logs/trace.txt ;
la reference Django figure aussi dans l'administration.

django : 6fc15b0e
2026-12-02 16:29:51,068 INFO prediction id=6fc15b0e version=1.0.0 proba=0.8899 duree_ms=122.7

mobile : a0e57629
2026-12-02 16:29:56,904 INFO prediction id=a0e57629 version=1.0.0 proba=0.8899 duree_ms=65.0

La capture trace-reference-journal.png presente ces lignes reelles extraites
de docker logs. Le journal ne contient ni montant, ni anciennete, ni frequence.
Les preflights CORS autorisent 8081 et 8082, et refusent 9999.
Voir logs/cors.txt et logs/cors-navigateur.txt.

## Verification et livraison

- API et Flask : 19 tests passes.
- Django : 5 tests passes, dont validation sans appel et protection CSRF.
- Service JavaScript : 8 tests passes, dont timeout apres en-tetes recus.
- Lint Expo, verification TypeScript et compilation web : reussis.
- Navigateur : 10 scenarios groupes passes, 21 captures reelles.
- Image Docker construite, API testee en conteneur ; configuration CORS restauree.
- Bonus APK et test telephone : non realises ; non requis pour le parcours web.
- .env, SQLite, identifiants admin, dependances et builds exclus de Git et de l'archive.

SHA-256 du modele : 107c9318a2d50c42b1001570717822139c6c9629a763ae2f2ded9b6d8a49054b
