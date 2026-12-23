import assert from 'node:assert/strict';
import { API } from './src/config.js';
import { predire } from './src/service.js';
const benali = { montant: 1800, anciennete: 30, freq_24h: 4, nuit: 1 };
async function essayer(cas, api, transaction, attendu, delaiMs) {
  const debut = Date.now();
  let resultat, erreur;
  try { resultat = await predire(api, transaction, delaiMs); }
  catch (e) { erreur = e.message; }
  if (attendu === 'ok') {
    assert.equal(erreur, undefined); assert.equal(resultat.probabilite, 0.8899);
    console.log(`${cas} -> fraude=${resultat.fraude} probabilite=${resultat.probabilite} version=${resultat.version_modele} ref=${resultat.id_requete}`);
  } else { assert.equal(erreur, attendu); console.log(`${cas} -> ${erreur}`); }
  console.log(`      (${Date.now() - debut} ms)`);
}
await essayer('1. dossier Benali', API, benali, 'ok');
await essayer('2. montant = -5', API, { ...benali, montant: -5 }, 'Donnees saisies invalides.');
await essayer('3. mauvaise cle', { ...API, cle: 'cle-perdue' }, benali, 'Application non autorisee.');
await essayer('4. API arretee', { ...API, url: 'http://localhost:8999' }, benali, 'Pas de connexion au service.');
await essayer('5. API muette (3 s)', { ...API, url: 'http://localhost:8998' }, benali, 'Le service ne repond pas, reessayez.', 3000);
