import { test } from 'node:test';
import assert from 'node:assert/strict';
import http from 'node:http';
import { predire } from '../src/service.js';
const benali = { montant: 1800, anciennete: 30, freq_24h: 4, nuit: 1 };
const reponse = { fraude: true, probabilite: 0.8899, version_modele: '1.0.0', id_requete: 'abc12345' };
async function serveur(handler, action) {
  const s = http.createServer(handler);
  await new Promise((r) => s.listen(0, '127.0.0.1', r));
  try { await action({ url: `http://127.0.0.1:${s.address().port}`, cle: 'test' }); }
  finally { s.closeAllConnections(); await new Promise((r) => s.close(r)); }
}
test('contrat, en-tetes et corps envoyes', async () => {
  await serveur(async (req, res) => {
    assert.equal(req.headers['x-api-key'], 'test');
    let corps = ''; for await (const c of req) corps += c;
    assert.deepEqual(JSON.parse(corps), benali);
    res.end(JSON.stringify(reponse));
  }, async (api) => assert.deepEqual(await predire(api, benali), reponse));
});
for (const [code, message] of [[401, 'Application non autorisee.'], [422, 'Donnees saisies invalides.'],
  [429, 'Trop de demandes, patientez une minute.'], [503, 'Erreur du service (503).']]) {
  test(`HTTP ${code}`, async () => serveur((req, res) => { res.writeHead(code); res.end(); },
    async (api) => assert.rejects(predire(api, benali), { message })));
}
test('delai sur serveur muet', async () => serveur(() => {}, async (api) =>
  assert.rejects(predire(api, benali, 80), { message: 'Le service ne repond pas, reessayez.' })));
test('delai sur corps bloque apres en-tetes', async () => serveur((req, res) => {
  res.writeHead(200); res.flushHeaders(); res.write('{');
}, async (api) => assert.rejects(predire(api, benali, 80), { message: 'Le service ne repond pas, reessayez.' })));
test('contrat de reponse invalide', async () => serveur((req, res) => res.end('{}'), async (api) =>
  assert.rejects(predire(api, benali), { message: 'Reponse du service invalide.' })));
