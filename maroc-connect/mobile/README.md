# Maroc Connect — application mobile

## Fonctionnement

Le code d’interface est dans `App.js` (React Native/Expo). Le même écran est
accessible dans Expo Web et dans le paquet Android `ma.marocconnect.mobile`.
L’APK embarque le bundle Expo Web dans une WebView Android et un pont local
qui appelle les trois routes FastAPI nécessaires. Il ne contient aucune clé
du serveur.

- Prévision : valeur, fourchette indicative, évolution récente, dernier parc.
- Historique : toutes les observations de la série (83 dans la version livrée).
- Connexion : adresse FastAPI, clé de session et actualisation.

La copie locale issue de `snapshot.json` est disponible sans serveur. Le
badge « En direct » s’affiche après une réponse REST réussie. La version
présentée prévoit 42 362 000 abonnements au T4 2026.

## Démonstration sur émulateur Android ou appareil USB

L’APK de démonstration signé localement se trouve dans
`../output/mobile/Maroc_Connect.apk` (Android 8 ou supérieur).
Il a été installé sur l’émulateur Android 36.1 du projet. Le test fonctionnel
de la variante Android de test a vérifié la copie locale, les 83 observations,
le refus d’une mauvaise clé et la prévision en direct. La version finale
est signée avec la même clé locale, sans mode de débogage WebView.
Le test sur téléphone physique reste à effectuer.

Depuis la racine du projet, avec FastAPI démarrée sur le port 8000 et un
seul appareil Android connecté :

```powershell
adb devices -l
adb install -r output/mobile/Maroc_Connect.apk
adb reverse tcp:8000 tcp:8000
adb shell am start -n ma.marocconnect.mobile/.MainActivity
```

Dans l'application, ouvrir Connexion, saisir http://127.0.0.1:8000 puis la
valeur locale de API_KEY dans le fichier .env du projet. Ne pas afficher
cette clé au jury. Cliquer sur « Vérifier et actualiser ». Le téléphone ou
l’émulateur transmet alors les requêtes au service hébergé sur le PC.
En cas de connexion distante, fournir une URL HTTPS accessible et une clé
spécifique à l’application. L’API du projet reste liée au poste local par
défaut.

## Recompiler l’Android APK

Prérequis : Android SDK Platform 36 et Build Tools 36.0.0, Java 17, Node.js.
Le script ne requiert ni compte cloud ni Gradle. Il produit une signature
de démonstration locale dans le dossier tmp du projet.

```powershell
cd mobile
npm ci
./android-app/build-android.ps1
```

Ne pas publier la clé de signature de démonstration. Pour la distribution
publique, configurer une signature de release et un serveur sécurisé.

## Version web

```powershell
cd mobile
npm ci
npm run export
python -m http.server 8082 --bind 127.0.0.1 --directory dist
```

http://127.0.0.1:8082/

Les rapports de preuve sont `reports/mobile-web-validation.json` et
`reports/mobile-android-validation.json`, à la racine du projet.

