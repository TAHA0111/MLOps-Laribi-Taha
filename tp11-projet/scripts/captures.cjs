// Validation dans un vrai navigateur ; require Playwright installe ou PLAYWRIGHT_MODULE.
const { chromium } = require(process.env.PLAYWRIGHT_MODULE || 'playwright');
const { spawn, spawnSync } = require('node:child_process');
const fs = require('node:fs');
const path = require('node:path');
const assert = require('node:assert/strict');
const racine = path.resolve(__dirname, '..');
const py = path.join(racine, '.venv', 'Scripts', 'python.exe');
const actifs = new Set();
const rapport = { date: new Date().toISOString(), tests: [], references: {} };
const docker = process.env.TP11_DOCKER === '1';
function lancer(nom, args, cwd = racine, env = {}) {
  const sortie = fs.openSync(path.join(racine, 'logs', nom + '.log'), 'a');
  const p = spawn(py, args, { cwd, env: { ...process.env, ...env }, windowsHide: true, stdio: ['ignore', sortie, sortie] });
  actifs.add(p); return p;
}
async function arreter(p) { if (!p) return; p.kill(); actifs.delete(p); await new Promise(r => setTimeout(r, 400)); }
async function pret(url) {
  const fin = Date.now() + 120000;
  while (Date.now() < fin) { try { if ((await fetch(url)).ok) return; } catch {} await new Promise(r => setTimeout(r, 500)); }
  throw Error('Serveur indisponible : ' + url);
}
function commandeDocker(...args) {
  const r = spawnSync('docker', args, { encoding: 'utf8', windowsHide: true });
  if (r.status !== 0) throw Error(r.stderr); return r.stdout;
}
let api;
async function demarrerApi(cors = true) {
  if (docker) {
    if (cors) commandeDocker('start', 'fraude-tp11');
    else commandeDocker('run', '-d', '--name', 'sans-cors-tp11', '-p', '8000:8000', '-e', 'API_KEY=cle-exemple-tp11-a-personnaliser', 'fraude-api:tp11');
  } else {
    api = lancer(cors ? 'api' : 'api-sans-cors', ['-m', 'uvicorn', 'api.main:app', '--host', '0.0.0.0', '--port', '8000'], path.join(racine, 'api'),
      { API_KEY: 'cle-exemple-tp11-a-personnaliser', ORIGINES_WEB: cors ? 'http://localhost:8081,http://localhost:8082' : '' });
  }
  await pret('http://localhost:8000/health');
}
async function stopperApi(cors = true) {
  if (docker) commandeDocker('stop', cors ? 'fraude-tp11' : 'sans-cors-tp11');
  else await arreter(api);
}
async function capture(page, nom) { await page.screenshot({ path: path.join(racine, 'captures', nom + '.png'), fullPage: true }); }
function noter(nom, detail) { rapport.tests.push({ nom, resultat: 'OK', detail }); console.log('OK ' + nom + ' : ' + detail); }

(async () => {
  let navigateur;
  try {
    await demarrerApi();
    lancer('django', ['web_django/manage.py', 'runserver', '8080', '--noreload']);
    let flask = lancer('flask-v1', ['-m', 'flask', '--app', 'web_flask.app_v1', 'run', '--port', '5000']);
    lancer('mobile-web', ['-m', 'http.server', '8081', '--directory', 'app_mobile/dist', '--bind', '127.0.0.1']);
    lancer('muet', ['muet.py']);
    await Promise.all([pret('http://localhost:5000'), pret('http://localhost:8080'), pret('http://localhost:8081')]);
    navigateur = await chromium.launch({ headless: true, executablePath: process.env.CHROME_PATH || 'C:/Program Files/Google/Chrome/Application/chrome.exe' });
    const page = await navigateur.newPage({ viewport: { width: 1050, height: 900 } });
    await page.goto('http://localhost:5000'); await page.getByRole('button', { name: 'Vérifier', exact: true }).click();
    await page.getByText('Probabilité : 0.8899', { exact: true }).waitFor(); await capture(page, 'flask-v1-benali');
    await page.locator('#montant').fill('-5'); await page.getByRole('button', { name: 'Vérifier', exact: true }).click();
    await page.getByText('Probabilité : 0.0011', { exact: true }).waitFor(); await capture(page, 'flask-v1-negatif');
    noter('Flask v1', 'Benali 0.8899 ; -5 accepte avec 0.0011');
    await arreter(flask); flask = lancer('flask-v2', ['-m', 'flask', '--app', 'web_flask.app', 'run', '--port', '5000']);
    await pret('http://localhost:5000'); await page.goto('http://localhost:5000');
    await page.getByRole('button', { name: 'Vérifier', exact: true }).click(); await page.getByText('Probabilité : 0.8899', { exact: true }).waitFor();
    await capture(page, 'flask-v2-benali');
    await page.locator('#montant').fill('-5'); await page.getByRole('button', { name: 'Vérifier', exact: true }).click();
    await page.getByRole('alert').waitFor(); await capture(page, 'flask-v2-negatif'); noter('Flask v2', '-5 refuse avant prediction');
    await page.goto('http://localhost:8080');
    await page.getByRole('button', { name: 'Vérifier', exact: true }).click(); await page.getByRole('status').waitFor();
    const texte = await page.getByRole('status').innerText(); assert(texte.includes('0,8899'));
    rapport.references.django = texte.match(/référence (\w+)/)[1]; await capture(page, 'django-benali');
    const nbAvant = fs.readFileSync(path.join(racine, 'logs', 'django.log'), 'utf8').length;
    await page.locator('#id_montant').fill('-5'); await page.locator('form').evaluate(f => { f.noValidate = true; });
    await page.getByRole('button', { name: 'Vérifier', exact: true }).click(); await page.locator('.errorlist').waitFor();
    await capture(page, 'django-negatif'); noter('Django validation', '-5 refuse par le serveur');
    for (const [montant, anciennete, freq, nuit] of [['250', '84', '1', false], ['12000', '2', '15', true]]) {
      await page.goto('http://localhost:8080'); await page.locator('#id_montant').fill(montant);
      await page.locator('#id_anciennete').fill(anciennete); await page.locator('#id_freq_24h').fill(freq);
      await page.locator('#id_nuit').setChecked(nuit); await page.getByRole('button', { name: 'Vérifier', exact: true }).click();
      await page.getByRole('status').waitFor(); await capture(page, 'django-' + montant);
    }
    // Compte admin local cree au prealable par preparer_admin.py.
    const admin = JSON.parse(fs.readFileSync(path.join(racine, 'admin-local.txt'), 'utf8'));
    await page.goto('http://localhost:8080/admin/'); await page.locator('#id_username').fill(admin.username);
    await page.locator('#id_password').fill(admin.password); await page.getByRole('button', { name: 'Connexion' }).click();
    await page.goto('http://localhost:8080/admin/fraude/verification/'); await page.locator('#result_list').waitFor();
    assert((await page.locator('#result_list').innerText()).includes(rapport.references.django));
    await page.setViewportSize({ width: 1700, height: 900 });
    await capture(page, 'django-administration');
    await page.setViewportSize({ width: 1050, height: 900 });
    noter('Historique Django', 'reference retrouvee dans administration');
    const mobile = await navigateur.newPage({ viewport: { width: 390, height: 844 }, deviceScaleFactor: 1 });
    mobile.setDefaultTimeout(15000); await mobile.goto('http://localhost:8081');
    await mobile.getByRole('button', { name: 'Vérifier', exact: true }).waitFor(); await capture(mobile, 'mobile-1-attente');
    await mobile.route('**/v1/predict', async route => { const r = await route.fetch(); await new Promise(r => setTimeout(r, 1500)); await route.fulfill({ response: r }); });
    await mobile.getByRole('button', { name: 'Vérifier', exact: true }).click();
    await mobile.getByText('Vérification en cours…', { exact: true }).waitFor();
    assert.equal(await mobile.getByRole('button', { name: 'Vérifier', exact: true }).getAttribute('aria-disabled'), 'true');
    await capture(mobile, 'mobile-2-chargement'); await mobile.getByText('Probabilité : 0.8899', { exact: true }).waitFor();
    await capture(mobile, 'mobile-3-resultat');
    rapport.references.mobile = (await mobile.getByText(/^Référence :/).innerText()).split(': ')[1];
    await mobile.unroute('**/v1/predict'); noter('Mobile Benali', '0.8899, version 1.0.0, reference ' + rapport.references.mobile);
    await mobile.getByRole('textbox', { name: 'Montant (MAD)', exact: true }).fill('-5');
    await mobile.getByRole('button', { name: 'Vérifier', exact: true }).click();
    await mobile.getByText('Donnees saisies invalides.', { exact: true }).waitFor(); await capture(mobile, 'mobile-4-erreur');
    noter('Mobile -5', 'Donnees saisies invalides.');
    await mobile.getByRole('textbox', { name: 'Montant (MAD)', exact: true }).fill('1800');
    await mobile.route('**/v1/predict', route => route.continue({ headers: { ...route.request().headers(), 'x-api-key': 'cle-perdue' } }));
    await mobile.getByRole('button', { name: 'Vérifier', exact: true }).click(); await mobile.getByText('Application non autorisee.', { exact: true }).waitFor();
    await capture(mobile, 'mobile-mauvaise-cle'); await mobile.unroute('**/v1/predict'); noter('Mobile mauvaise cle', 'Application non autorisee.');
    await stopperApi(); await mobile.getByRole('button', { name: 'Vérifier', exact: true }).click();
    await mobile.getByText('Pas de connexion au service.', { exact: true }).waitFor(); await capture(mobile, 'mobile-api-arretee');
    await page.goto('http://localhost:8080'); await page.getByRole('button', { name: 'Vérifier', exact: true }).click();
    await page.getByRole('alert').waitFor(); await capture(page, 'django-api-arretee');
    await page.goto('http://localhost:5000'); await page.getByRole('button', { name: 'Vérifier', exact: true }).click();
    await page.getByText('Probabilité : 0.8899', { exact: true }).waitFor(); await capture(page, 'flask-api-arretee');
    noter('API arretee', 'mobile et Django : message clair ; Flask reste autonome');
    // La meme fonction predire contacte le vrai serveur muet via reecriture du port.
    await mobile.route('**/v1/predict', route => route.continue({ url: 'http://localhost:8998/v1/predict' }));
    await mobile.getByRole('button', { name: 'Vérifier', exact: true }).click(); await mobile.getByText('Le service ne repond pas, reessayez.', { exact: true }).waitFor();
    await capture(mobile, 'mobile-api-muette'); await mobile.unroute('**/v1/predict'); noter('API muette', 'delai de 8 s, ecran recuperable');
    await demarrerApi(false); const erreurs = []; mobile.on('console', msg => { if (msg.type() === 'error') erreurs.push(msg.text()); });
    await mobile.reload(); await mobile.getByRole('button', { name: 'Vérifier', exact: true }).click();
    await mobile.getByText('Pas de connexion au service.', { exact: true }).waitFor(); await capture(mobile, 'mobile-sans-cors');
    fs.writeFileSync(path.join(racine, 'logs', 'cors-navigateur.txt'), erreurs.join('\n'));
    await stopperApi(false); if (docker) commandeDocker('rm', 'sans-cors-tp11'); await demarrerApi();
    noter('CORS absent', 'requete bloquee dans un vrai navigateur puis configuration restauree');
    if (docker) {
      const logs = spawnSync('docker', ['logs', 'fraude-tp11'], { encoding: 'utf8', windowsHide: true });
      fs.writeFileSync(path.join(racine, 'logs', 'conteneur.txt'), logs.stdout + logs.stderr);
    }
    fs.writeFileSync(path.join(racine, 'logs', 'validation-navigateur.json'), JSON.stringify(rapport, null, 2));
  } finally {
    if (navigateur) await navigateur.close(); for (const p of actifs) p.kill();
    fs.writeFileSync(path.join(racine, 'logs', 'validation-navigateur.json'), JSON.stringify(rapport, null, 2));
  }
})().catch(e => { console.error(e); process.exitCode = 1; });
