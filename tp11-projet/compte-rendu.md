# Compte rendu TP11 - Applications web et mobile pour le modele

**Etudiant : Laribi Taha**  
**Date : 2 decembre 2026**  
**Parcours : React Native / Expo, navigateur**

## Objectif et architecture

Le TP relie le modele du TP10 a plusieurs interfaces de controle de fraude.
Flask charge directement `model.pkl`. Django appelle l'API REST et conserve les
verifications dans SQLite. L'application React Native appelle le meme contrat
depuis une couche service independante de son ecran.

Chemin mobile : formulaire -> service JavaScript -> preflight CORS -> API
authentifiee -> validation Pydantic -> modele -> reponse et reference -> ecran.
Chemin Django : formulaire valide -> requete serveur vers l'API -> resultat ->
enregistrement Verification -> gabarit et administration. CORS ne concerne pas
la requete serveur de Django. Flask ne depend pas de la disponibilite de l'API.

## Realisation

Le modele original du TP10 est copie sans modification. L'API charge le modele
une fois, verifie la cle par comparaison a temps constant, limite le debit et lit
les origines autorisees dans l'environnement. Les donnees doivent respecter les
bornes et les champs supplementaires sont refuses. Le journal contient la
reference, la version, la probabilite et la duree, sans le dossier saisi.

Flask v1 est garde dans `web_flask/app_v1.py` pour montrer le resultat absurde
sur un montant negatif. Flask v2 valide avant toute prediction avec le schema
partage de l'API. Cet import ne lance aucun serveur et n'exige aucune cle.
Contrairement a la verification numerique minimale de l'enonce, les types
entiers et les nombres finis sont egalement controles.

Django dispose du modele Verification, d'un formulaire borne, d'une vue qui
appelle l'API avec un delai de cinq secondes, d'un gabarit protege par CSRF et
d'une administration filtrable et consultable par reference. Une ligne n'est
creee que pour une reponse valide. La version du modele est aussi conservee.
Le secret de session Django est genere localement et ignore par Git.

La couche service mobile traduit 401, 422 et 429 en messages, gere les pannes
reseau et limite a huit secondes l'attente des en-tetes et du corps de reponse.
Une reponse JSON hors contrat est refusee. L'ecran presente quatre etats :
attente, chargement, resultat et erreur. Le bouton et les saisies sont bloques
pendant l'appel et un verrou empeche deux soumissions simultanees.

Les resultats mesures, references et captures figurent dans `bilan-tp11.md` et
les preuves dans `logs/`. Les captures proviennent de l'application executee,
pas de maquettes. Le test telephone en mode avion ne concerne pas ce parcours.

## 1. Pourquoi le modele accepte-t-il -5 ? Ou valider ?

Un modele statistique calcule sur les nombres qu'il recoit ; il ne connait pas
les contraintes metier d'un montant. La version 1 de Flask ne controle que la
conversion en nombre : -5 reste donc une entree calculable et obtient 0.0011.
Il faut verifier avant de predire : formulaire HTML pour l'aide immediate,
Flask v2 avec le schema partage, formulaire Django cote serveur, et Pydantic
dans l'API. Le serveur reste l'autorite meme si la validation du navigateur est
contournee. Le mobile transmet la saisie a l'API et affiche son refus 422.

## 2. Flask local ou API centralisee pour une nouvelle version ?

Flask embarque une copie du modele. Une nouvelle version impose de remplacer
le fichier et de redemarrer chaque application qui le charge. Les controles
doivent rester coherents entre applications. Avec Django et le mobile, le
modele est centralise dans l'API : on remplace le deploiement de celle-ci et les
clients continuent de fonctionner si le contrat reste compatible. La version
renvoyee permet d'identifier le modele utilise. Le cout est une dependance au
reseau et a la disponibilite du service.

## 3. Roles des fichiers Django et historique

`models.py` definit la structure de la table Verification. `forms.py` declare
les champs et leur validation. `views.py` traite la requete, appelle l'API et
enregistre les succes. `urls.py` associe les adresses aux vues. `admin.py`
configure la consultation de l'historique. Les gabarits affichent le formulaire
et le resultat. Les migrations materialisent l'evolution du schema en base.

La base du site garde les valeurs de la transaction, la date, le verdict, la
probabilite, la version et la reference pour permettre le suivi metier. Le
journal de l'API garde seulement les metadonnees techniques de prediction ; il
ne recopie pas les donnees du dossier. La reference commune relie les deux.

## 4. Pourquoi CORS seulement dans le navigateur ? Et le port 8090 ?

Le navigateur impose la politique de meme origine. Une page 8081 ou 8082 et
l'API 8000 ont des origines differentes. Le JSON et l'en-tete X-API-Key
declenchent une preverification OPTIONS. L'API doit autoriser l'origine, la
methode et les en-tetes. Django contacte l'API depuis son serveur et une
application native utilise son reseau natif : cette politique du navigateur
ne s'y applique pas. CORS n'est pas un mecanisme d'authentification.

Pour une page sur 8090, ajouter `http://localhost:8090` a `ORIGINES_WEB` dans
`api/.env`, puis redemarrer l'API ou recreer le conteneur avec ce fichier.
Un simple `docker restart` ne recharge pas un fichier env modifie a l'exterieur.

## 5. localhost, 10.0.2.2 et vrai telephone

Dans l'emulateur, localhost designe l'emulateur lui-meme. L'adresse speciale
10.0.2.2 designe le poste hote depuis l'emulateur Android. Chrome sur le poste
doit utiliser localhost ; il ne dispose pas de cette passerelle speciale.
Dans le parcours Flutter propose, `kIsWeb` distingue navigateur et application
native pour choisir l'adresse. Dans le parcours retenu, la configuration
React Native et EXPO_PUBLIC_API_URL jouent ce role. Pour un vrai telephone,
utiliser l'IP Wi-Fi du poste (172.20.10.2 pendant la seance), avec le meme reseau,
l'API sur 0.0.0.0 et un pare-feu autorisant ce trafic prive.

## 6. Pourquoi tester la couche service avant l'ecran ?

Les essais separent les erreurs de contrat, de cle, de reseau et de delai des
problemes d'affichage. Ils sont reproductibles depuis Node et les memes
messages sont repris par l'ecran. Sans delai, un serveur qui accepte une
connexion puis ne repond jamais peut laisser la promesse en attente et le
bouton bloque sans limite applicative. AbortController annule l'attente ; le
minuteur reste actif jusqu'a la lecture complete du corps.

## 7. Les quatre etats et le bouton desactive

Attente : le formulaire est pret. Chargement : indicateur et bouton desactive.
Resultat : verdict, probabilite, version et reference. Erreur : message clair
et possibilite de recommencer. Au lancement d'un nouvel appel, l'ancien
resultat et l'ancienne erreur sont effaces. Desactiver le bouton et verrouiller
l'appel evitent les doublons, les lignes d'historique multiples et les courses
entre deux reponses. Le bloc finally restaure l'interaction apres succes ou echec.

## 8. Pourquoi passer en conteneur sans changer les applications ?

Les clients connaissent une adresse, un en-tete d'authentification et un
contrat JSON. Le conteneur expose le meme port 8000, le meme endpoint et le
meme modele. La cle et les origines lui sont injectees au lancement. Ce
changement d'environnement d'execution est transparent pour les clients tant
que le contrat et l'adresse restent stables.

## 9. Quand la cle reste-t-elle secrete ? Application grand public ?

La cle lue par Django reste dans le processus serveur et n'est pas envoyee
dans le HTML. Elle peut donc rester secrete si le serveur et ses fichiers sont
proteges. Une cle dans le bundle JavaScript ou une application mobile est
extractible : l'exclure de Git ne la rendrait pas secrete dans l'application
livree. Une application grand public utilise une authentification utilisateur
et des jetons courts, des autorisations cote serveur, des limites et une
rotation/revocation. Un backend peut conserver les secrets du service ML.

## 10. HTTP en clair Android et publication

Le HTTP local est acceptable pour cette demonstration. Avant publication,
exposer l'API en HTTPS avec un certificat valide, configurer les clients avec
l'adresse HTTPS et verifier normalement les certificats. Supprimer les
autorisations generales de trafic en clair dans la configuration native ou le
plugin de construction Android. Ne pas embarquer de secret serveur, desactiver
le mode debug des sites et utiliser des serveurs de production. Le bonus APK
n'est pas necessaire au parcours navigateur realise.

## Sources

- Enonce local : TP11-applications-web-Flask-Django-et-mobile-Windows-v1.pdf, 26 pages.
- Expo SDK 58 : https://docs.expo.dev/versions/v58.0.0/
- Django 5.2, formulaires : https://docs.djangoproject.com/en/5.2/topics/forms/
- React Native, TextInput : https://reactnative.dev/docs/textinput
