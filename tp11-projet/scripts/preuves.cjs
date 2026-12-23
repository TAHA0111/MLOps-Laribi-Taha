const { chromium } = require(process.env.PLAYWRIGHT_MODULE || 'playwright');
const { spawn, spawnSync } = require('node:child_process');
const fs = require('node:fs'); const path = require('node:path');
const racine = path.resolve(__dirname, '..'); const py = path.join(racine, '.venv/Scripts/python.exe');
function lancer(args) { return spawn(py, args, { cwd: racine, windowsHide: true, stdio: 'ignore' }); }
async function attendre(url) {
  for (let i = 0; i < 120; i++) { try { if ((await fetch(url)).ok) return; } catch {} await new Promise(r => setTimeout(r, 500)); }
  throw Error('Service absent : ' + url);
}
(async () => {
  const django = lancer(['web_django/manage.py', 'runserver', '8080', '--noreload']);
  const muet = lancer(['muet.py']); let browser;
  try {
    await attendre('http://localhost:8080');
    const essai = spawnSync(process.execPath, ['--no-warnings', 'essai.mjs'], { cwd: path.join(racine, 'app_mobile'), encoding: 'utf8', windowsHide: true });
    fs.writeFileSync(path.join(racine, 'logs/service-cinq-cas.txt'), essai.stdout + essai.stderr);
    if (essai.status !== 0) throw Error(essai.stderr);
    console.log(essai.stdout);
    const cors = spawnSync(py, ['api/verifier_cors.py'], { cwd: racine, encoding: 'utf8', windowsHide: true });
    fs.writeFileSync(path.join(racine, 'logs/cors.txt'), cors.stdout + cors.stderr); if (cors.status !== 0) throw Error(cors.stderr);
    const ip = process.env.TP11_LAN_IP || '172.20.10.2';
    const lan = await fetch(`http://${ip}:8000/health`);
    fs.writeFileSync(path.join(racine, 'logs/adresse-lan.txt'), `IP Wi-Fi : ${ip}\nGET /health : ` + lan.status + '\n' + await lan.text());
    const logs = spawnSync('docker', ['logs', 'fraude-tp11'], { encoding: 'utf8', windowsHide: true });
    const journal = logs.stdout + logs.stderr; fs.writeFileSync(path.join(racine, 'logs/conteneur.txt'), journal);
    const rapport = JSON.parse(fs.readFileSync(path.join(racine, 'logs/validation-navigateur.json'), 'utf8'));
    const lignes = Object.entries(rapport.references).map(([client, ref]) => {
      const ligne = journal.split('\n').find(l => l.includes('prediction id=' + ref));
      if (!ligne) throw Error('Reference absente : ' + ref); return client + ' : ' + ref + '\n' + ligne;
    }).join('\n\n');
    fs.writeFileSync(path.join(racine, 'logs/trace.txt'), lignes);
    browser = await chromium.launch({ headless: true, executablePath: 'C:/Program Files/Google/Chrome/Application/chrome.exe' });
    const page = await browser.newPage({ viewport: { width: 1700, height: 820 } });
    const compte = JSON.parse(fs.readFileSync(path.join(racine, 'admin-local.txt'), 'utf8'));
    await page.goto('http://localhost:8080/admin/'); await page.locator('#id_username').fill(compte.username);
    await page.locator('#id_password').fill(compte.password); await page.getByRole('button', { name: 'Connexion' }).click();
    await page.goto('http://localhost:8080/admin/fraude/verification/'); await page.locator('#result_list').waitFor();
    await page.screenshot({ path: path.join(racine, 'captures/django-administration.png'), fullPage: true });
    const echapper = v => v.replaceAll('&', '&amp;').replaceAll('<', '&lt;');
    await page.setViewportSize({ width: 1200, height: 650 });
    await page.setContent('<html lang="fr"><meta charset="utf-8"><style>body{background:#14213d;color:#e5f6ff;font:18px Arial;padding:40px}h1{color:#7fe3cd}pre{white-space:pre-wrap;font:17px monospace;line-height:1.8}</style><h1>TP11 - Trace de bout en bout</h1><p>References affichees et lignes reelles de docker logs fraude-tp11</p><pre>' + echapper(lignes) + '</pre></html>');
    await page.screenshot({ path: path.join(racine, 'captures/trace-reference-journal.png'), fullPage: true });
    const corsErreur = fs.readFileSync(path.join(racine, 'logs/cors-navigateur.txt'), 'utf8');
    await page.setContent('<html lang="fr"><meta charset="utf-8"><style>body{background:#14213d;color:#e5f6ff;font:18px Arial;padding:40px}h1{color:#7fe3cd}pre{white-space:pre-wrap;font:16px monospace;line-height:1.7}</style><h1>TP11 - Refus CORS mesure dans Chrome</h1><pre>' + echapper(corsErreur) + '</pre></html>');
    await page.screenshot({ path: path.join(racine, 'captures/cors-console.png'), fullPage: true });
    console.log('Preuves, trace et captures complementaires enregistrees.');
  } finally { if (browser) await browser.close(); django.kill(); muet.kill(); }
})().catch(e => { console.error(e); process.exitCode = 1; });
