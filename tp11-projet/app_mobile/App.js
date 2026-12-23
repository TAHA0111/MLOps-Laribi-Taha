import { useRef, useState } from 'react';
import { ActivityIndicator, Pressable, ScrollView, StyleSheet, Switch, Text, TextInput, View } from 'react-native';
import { StatusBar } from 'expo-status-bar';
import { API } from './src/config';
import { predire } from './src/service';

export default function App() {
  const [champs, setChamps] = useState({ montant: '1800', anciennete: '30', freq_24h: '4' });
  const [nuit, setNuit] = useState(true);
  const [enCours, setEnCours] = useState(false);
  const [resultat, setResultat] = useState(/** @type {import('./src/service').Prediction | null} */ (null));
  const [erreur, setErreur] = useState(/** @type {string | null} */ (null));
  const verrou = useRef(false);
  async function verifier() {
    if (verrou.current) return;
    verrou.current = true;
    setEnCours(true); setResultat(null); setErreur(null);
    /** @param {string} v */
    const nombre = (v) => v.trim() ? Number(v.trim().replace(',', '.')) : NaN;
    try {
      setResultat(await predire(API, {
        montant: nombre(champs.montant), anciennete: nombre(champs.anciennete),
        freq_24h: nombre(champs.freq_24h), nuit: nuit ? 1 : 0,
      }));
    } catch (e) { setErreur(e instanceof Error ? e.message : 'Erreur inattendue.'); }
    finally { verrou.current = false; setEnCours(false); }
  }
  /** @param {'montant' | 'anciennete' | 'freq_24h'} nom @param {string} libelle */
  const champ = (nom, libelle) => (
    <View key={nom}><Text style={s.libelle}>{libelle}</Text>
      <TextInput accessibilityLabel={libelle} style={s.saisie} keyboardType="numeric"
        value={champs[nom]} editable={!enCours}
        onChangeText={(v) => setChamps((avant) => ({ ...avant, [nom]: v }))} />
    </View>
  );
  return (
    <View style={s.ecran}>
      <StatusBar style="light" />
      <View style={s.entete}><Text style={s.surtitre}>BANQUE · CONTRÔLE DES TRANSACTIONS</Text>
        <Text style={s.titre}>Contrôle de fraude</Text></View>
      <ScrollView contentContainerStyle={s.corps} keyboardShouldPersistTaps="handled">
        <View style={s.formulaire}>
          <Text style={s.intro}>Vérifiez une transaction</Text>
          <Text style={s.aide}>Renseignez les informations pour évaluer le risque.</Text>
          {champ('montant', 'Montant (MAD)')}
          {champ('anciennete', 'Ancienneté du compte (mois)')}
          {champ('freq_24h', 'Opérations sur 24 h')}
          <View style={s.ligne}><Text style={s.libelle}>Opération de nuit</Text>
            <Switch accessibilityLabel="Opération de nuit" value={nuit} onValueChange={setNuit} disabled={enCours} />
          </View>
          <Pressable accessibilityRole="button" accessibilityLabel="Vérifier"
            accessibilityState={{ disabled: enCours, busy: enCours }}
            style={[s.bouton, enCours && s.inactif]} disabled={enCours} onPress={verifier}>
            {enCours ? <View style={s.chargement}><ActivityIndicator color="#fff" /><Text style={s.texteBouton}>Vérification en cours…</Text></View>
              : <Text style={s.texteBouton}>Vérifier</Text>}
          </Pressable>
          {!enCours && !resultat && !erreur && <Text style={s.attente}>Prêt pour la vérification.</Text>}
          {resultat && <View accessibilityLiveRegion="polite" style={[s.carte, resultat.fraude ? s.rouge : s.vert]}>
            <Text style={s.verdict}>{resultat.fraude ? 'Fraude probable' : 'Transaction normale'}</Text>
            <Text>Probabilité : {resultat.probabilite.toFixed(4)}</Text>
            <Text style={s.petit}>Modèle {resultat.version_modele}</Text>
            <Text selectable style={s.petit}>Référence : {resultat.id_requete}</Text>
          </View>}
          {erreur && <View accessibilityRole="alert" style={[s.carte, s.rouge]}><Text style={s.verdict}>{erreur}</Text><Text>Vous pouvez corriger la saisie et réessayer.</Text></View>}
        </View>
      </ScrollView>
    </View>
  );
}

const s = StyleSheet.create({
  ecran: { flex: 1, backgroundColor: '#F2F5FB' },
  entete: { backgroundColor: '#1B2A5B', paddingTop: 56, paddingBottom: 24, paddingHorizontal: 22 },
  surtitre: { color: '#7FE3CD', fontSize: 11, fontWeight: 'bold', letterSpacing: 1 },
  titre: { color: '#fff', fontSize: 27, fontWeight: 'bold', marginTop: 9 },
  corps: { padding: 20, alignItems: 'center' },
  formulaire: { width: '100%', maxWidth: 540, backgroundColor: '#fff', padding: 22, borderRadius: 14 },
  intro: { fontSize: 20, fontWeight: 'bold', color: '#22304F' },
  aide: { color: '#667085', marginTop: 8, lineHeight: 21 },
  libelle: { fontWeight: 'bold', color: '#22304F', marginTop: 18, marginBottom: 6 },
  saisie: { backgroundColor: '#fff', borderWidth: 1, borderColor: '#AEBED5', borderRadius: 6, padding: 11, fontSize: 17 },
  ligne: { flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center', marginTop: 8 },
  bouton: { backgroundColor: '#008873', borderRadius: 8, padding: 15, alignItems: 'center', marginTop: 24 },
  inactif: { backgroundColor: '#6A9F97' }, chargement: { flexDirection: 'row', alignItems: 'center', gap: 10 },
  texteBouton: { color: '#fff', fontSize: 16, fontWeight: 'bold' },
  attente: { marginTop: 18, color: '#667085', textAlign: 'center' },
  carte: { marginTop: 22, padding: 16, borderRadius: 8, gap: 5 },
  vert: { backgroundColor: '#D6F1EA' }, rouge: { backgroundColor: '#FDF1F0' },
  verdict: { fontWeight: 'bold', fontSize: 17, color: '#22304F' }, petit: { color: '#525F78', fontSize: 13 },
});
