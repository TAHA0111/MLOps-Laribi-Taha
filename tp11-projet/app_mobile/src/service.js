/** @typedef {{fraude: boolean, probabilite: number, version_modele: string, id_requete: string}} Prediction */
export class ErreurService extends Error {}
/** @type {Record<number, string>} */
const MESSAGES = {
  401: 'Application non autorisee.',
  422: 'Donnees saisies invalides.',
  429: 'Trop de demandes, patientez une minute.',
};
/**
 * @param {{url: string, cle: string}} api
 * @param {{montant: number, anciennete: number, freq_24h: number, nuit: number}} transaction
 * @param {number} delaiMs
 * @returns {Promise<Prediction>}
 */
export async function predire(api, transaction, delaiMs = 8000) {
  const controle = new AbortController();
  const minuteur = setTimeout(() => controle.abort(), delaiMs);
  try {
    const r = await fetch(`${api.url}/v1/predict`, {
      method: 'POST', headers: { 'Content-Type': 'application/json', 'X-API-Key': api.cle },
      body: JSON.stringify(transaction), signal: controle.signal,
    });
    if (!r.ok) throw new ErreurService(MESSAGES[r.status] ?? `Erreur du service (${r.status}).`);
    // Le delai couvre aussi le corps de la reponse.
    const p = await r.json();
    if (typeof p.fraude !== 'boolean' || !Number.isFinite(p.probabilite)
      || p.probabilite < 0 || p.probabilite > 1 || typeof p.version_modele !== 'string'
      || !p.version_modele || typeof p.id_requete !== 'string' || !p.id_requete) {
      throw new ErreurService('Reponse du service invalide.');
    }
    return p;
  } catch (e) {
    if (e instanceof ErreurService) throw e;
    if (controle.signal.aborted) throw new ErreurService('Le service ne repond pas, reessayez.');
    if (e instanceof SyntaxError) throw new ErreurService('Reponse du service invalide.');
    throw new ErreurService('Pas de connexion au service.');
  } finally { clearTimeout(minuteur); }
}
