import React, { useState } from 'react';
import {
  ActivityIndicator, Pressable, SafeAreaView, ScrollView, StyleSheet, Text, TextInput, View,
} from 'react-native';
import snapshot from './snapshot.json';

const palette = {
  navy: '#142e38', green: '#087f70', mint: '#65d6b5', paper: '#f3f6f5',
  dark: '#182d38', muted: '#687e83', border: '#dce8e4', amber: '#bb8237',
};
const tabs = [
  ['overview', 'Prévision'], ['history', 'Historique'], ['settings', 'Connexion'],
];
const fmt = (n) => Math.round(n).toLocaleString('fr-FR');
const millions = (n, decimals = 2) => (n / 1e6).toFixed(decimals).replace('.', ',');
const quarter = (q) => 'T' + q.slice(-1) + ' ' + q.slice(0, 4);
const dateLabel = (q) => q.slice(0, 4) + ' · T' + q.slice(-1);

function checkBase(input) {
  const base = input.trim().replace(/\/+$/, '');
  const parsed = new URL(base);
  if (parsed.username || parsed.password || parsed.search || parsed.hash || parsed.pathname !== '/') {
    throw new Error('Saisissez uniquement l’adresse du service (hôte et port).');
  }
  const local = ['127.0.0.1', 'localhost', '10.0.2.2'].includes(parsed.hostname);
  if (parsed.protocol !== 'https:' && !(parsed.protocol === 'http:' && local)) {
    throw new Error('HTTPS est requis pour un service distant. HTTP est réservé au poste local et à l’émulateur.');
  }
  return base;
}

function apiError(status) {
  if (status === 401) return 'Clé incorrecte. Vérifiez la clé d’accès.';
  if (status === 409) return 'Le modèle a changé pendant la requête. Réessayez.';
  if (status === 429) return 'Quota dépassé. Réessayez dans une minute.';
  return 'Service momentanément indisponible (HTTP ' + status + ').';
}

async function request(base, key, path, payload, signal) {
  // The installable Android package embeds this UI and supplies an HTTPS bridge.
  const bridge = globalThis.MarocConnectNative;
  if (bridge && typeof bridge.request === 'function') {
    const raw = await new Promise((resolve, reject) => {
      setTimeout(() => {
        try { resolve(bridge.request(base, key, path, payload ? JSON.stringify(payload) : '')); }
        catch (err) { reject(err); }
      }, 0);
    });
    const response = JSON.parse(raw);
    if (response.error) throw new Error(response.error);
    if (response.status < 200 || response.status >= 300) throw new Error(apiError(response.status));
    return JSON.parse(response.body);
  }
  const response = await fetch(base + path, {
    method: payload ? 'POST' : 'GET',
    headers: { 'X-API-Key': key, 'Content-Type': 'application/json' },
    body: payload ? JSON.stringify(payload) : undefined,
    signal,
  });
  if (!response.ok) throw new Error(apiError(response.status));
  return await response.json();
}

function validateResult(result, history, model) {
  if (!result || !Array.isArray(history) || !history.length ||
    !history.every((r) => typeof r.quarter === 'string' && Number.isFinite(r.subscriptions)) ||
    !['subscriptions','lower','upper'].every((f) => Number.isFinite(result[f])) ||
    result.model_version !== model.version || history[history.length - 1].quarter !== result.as_of) {
    throw new Error('La réponse de prévision a un format inattendu ou la version a changé. Réessayez.');
  }
}

function SmallMetric({ label, value, caption, color }) {
  return (
    <View style={s.metric}>
      <Text style={s.label}>{label}</Text>
      <Text style={[s.metricNumber, color && { color }]}>{value}</Text>
      <Text style={s.caption}>{caption}</Text>
    </View>
  );
}

function TrendChart({ history, result }) {
  const data = history.slice(-7).map((r) => ({ ...r, predicted: false }));
  data.push({ quarter: result.quarter, subscriptions: result.subscriptions, predicted: true });
  const max = Math.max(50e6, Math.ceil(Math.max(...data.map((r) => r.subscriptions)) / 10e6) * 10e6);
  return (
    <View accessibilityLabel="Graphique du parc Internet sur huit trimestres" style={s.panel}>
      <View style={s.rowBetween}>
        <Text style={s.h2}>Évolution récente</Text>
        <Text style={s.caption}>Millions</Text>
      </View>
      <View style={s.chart}>
        <View style={s.axis}>
          {[max, max / 2, 0].map((v) => <Text key={v} style={s.tick}>{Math.round(v / 1e6)}</Text>)}
        </View>
        <View style={s.chartContent}>
          <View style={s.gridLine} />
          <View style={[s.gridLine, { top: '50%' }]} />
          <View style={[s.gridLine, { bottom: 0, top: 'auto' }]} />
          <View style={s.barRow}>
            {data.map((r) => (
              <View key={r.quarter} style={s.barSlot}>
                <View style={[s.bar, {
                  height: (r.subscriptions / max * 100) + '%',
                  backgroundColor: r.predicted ? palette.amber : palette.green,
                  opacity: r.predicted ? 1 : 0.8,
                }]} />
              </View>
            ))}
          </View>
        </View>
      </View>
      <View style={s.xAxis}>{data.map((r) => <Text key={r.quarter} style={s.xTick}>
        {r.quarter.slice(2, 4)}{'\n'}T{r.quarter.slice(-1)}
      </Text>)}</View>
      <View style={[s.rowBetween, { marginTop: 14 }]}>
        <Text style={s.caption}><Text style={{ color: palette.green }}>● </Text>Observé</Text>
        <Text style={s.caption}><Text style={{ color: palette.amber }}>● </Text>Prévision</Text>
      </View>
    </View>
  );
}

export default function App() {
  const [tab, setTab] = useState('overview');
  const [url, setUrl] = useState('http://127.0.0.1:8000');
  const [key, setKey] = useState('');
  const [loading, setLoading] = useState(false);
  const [data, setData] = useState(snapshot);
  const [live, setLive] = useState(false);
  const [error, setError] = useState('');
  const [lastSync, setLastSync] = useState('');
  const result = data.forecast;
  const last = data.history[data.history.length - 1];
  const change = ((result.subscriptions / last.subscriptions - 1) * 100).toFixed(1).replace('.', ',');
  const band = millions(result.lower) + ' – ' + millions(result.upper);

  async function connect() {
    if (loading) return;
    setLoading(true);
    setError('');
    const controller = new AbortController();
    const timeout = setTimeout(() => controller.abort(), 18000);
    try {
      const base = checkBase(url);
      const cleanKey = key.trim();
      if (!cleanKey) throw new Error('Saisissez une clé d’accès.');
      const model = await request(base, cleanKey, '/v1/model-info', null, controller.signal);
      const history = await request(base, cleanKey, '/v1/history', null, controller.signal);
      const forecast = await request(base, cleanKey, '/v1/predict', { as_of: model.last_quarter }, controller.signal);
      validateResult(forecast, history, model);
      setData({ forecast, history, metrics: model.metrics });
      setLive(true);
      setLastSync(new Date().toLocaleTimeString('fr-FR', { hour: '2-digit', minute: '2-digit' }));
      setTab('overview');
    } catch (err) {
      if (err.name === 'AbortError') setError('Le serveur ne répond pas. Vérifiez son adresse.');
      else if (err.message.includes('fetch') || err.message.includes('Network')) {
        setError('Connexion réseau impossible. Vérifiez le serveur et l’adresse.');
      } else setError(err.message);
      setLive(false);
    } finally {
      clearTimeout(timeout);
      setLoading(false);
    }
  }

  function clearSession() {
    setKey('');
    setData(snapshot);
    setLive(false);
    setError('');
    setLastSync('');
    setTab('overview');
  }

  return (
    <SafeAreaView style={s.safe}>
      <View style={s.shell}>
        <View style={s.header}>
          <View style={s.rowBetween}>
            <View>
              <Text style={s.brand}><Text>maroc</Text><Text style={{ color: palette.mint, fontWeight: '400' }}>connect.</Text></Text>
              <Text style={s.eyebrow}>OBSERVATOIRE INTERNET</Text>
            </View>
            <View style={s.status}>
              <View style={[s.dot, { backgroundColor: live ? palette.mint : '#e9b86d' }]} />
              <Text style={s.statusText}>{live ? 'En direct' : 'Copie locale'}</Text>
            </View>
          </View>
          <Text style={s.sectionTitle}>{tab === 'history' ? 'L’évolution du parc' : tab === 'settings' ? 'Accès au service' : 'Le prochain trimestre'}</Text>
        </View>
        <ScrollView style={s.scroll} contentContainerStyle={s.page} keyboardShouldPersistTaps="handled">
          {tab === 'overview' && <>
            <View style={s.hero}>
              <Text style={s.heroKicker}>PRÉVISION · {quarter(result.quarter).toUpperCase()}</Text>
              <View style={s.valueRow}>
                <Text style={s.big}>{millions(result.subscriptions)}</Text>
                <Text style={s.unit}>millions</Text>
              </View>
              <Text style={s.heroSubtitle}>abonnements Internet au Maroc</Text>
              <View style={s.heroLine} />
              <Text style={s.heroBand}>Fourchette indicative · {band} M</Text>
              <Text style={s.heroMeta}>{live ? 'Synchronisé à ' + lastSync : 'Prévision sauvegardée le 7 déc. 2026'} · Base {quarter(result.as_of)}</Text>
            </View>
            <View style={s.metricsRow}>
              <SmallMetric label="DERNIER PARC" value={millions(last.subscriptions) + ' M'} caption={quarter(last.quarter)} />
              <SmallMetric label="VARIATION ESTIMÉE" value={change + ' %'} caption="Trimestre suivant" color={palette.green} />
            </View>
            <TrendChart history={data.history} result={result} />
            <View style={s.panel}>
              <Text style={s.h2}>Comprendre la prévision</Text>
              <Text style={s.paragraph}>La méthode {result.model_kind === 'seasonal' ? 'saisonnière reprend la variation du même trimestre un an plus tôt.' : result.model_kind + ' estime le nombre du prochain trimestre.'}</Text>
              <Text style={s.caption}>Erreur absolue moyenne du test historique</Text>
              <Text style={s.metricNumber}>{fmt(data.metrics.mae)} abonnements</Text>
              <Text style={s.caption}>Version {result.model_version}</Text>
            </View>
            <Pressable accessibilityRole="button" onPress={() => { if (live) connect(); else setTab('settings'); }} style={s.button}>
              <Text style={s.buttonText}>{loading ? 'Actualisation…' : live ? 'Actualiser la prévision' : 'Connecter le service'}</Text>
            </Pressable>
            {loading && <ActivityIndicator color={palette.green} />}
            {!!error && <Text style={s.error} accessibilityRole="alert">{error}</Text>}
          </>}
          {tab === 'history' && <>
            <View style={s.panel}>
              <Text style={s.h2}>Du T1 2006 au dernier trimestre</Text>
              <Text style={s.paragraph}>Consultez les valeurs trimestrielles utilisées par la prévision.</Text>
              <Text style={s.label}>{data.history.length} OBSERVATIONS</Text>
            </View>
            <View style={s.panel}>
              <View style={s.rowBetween}><Text style={s.label}>TRIMESTRE</Text><Text style={s.label}>ABONNEMENTS</Text></View>
              {[...data.history].reverse().map((row, i) => (
                <View key={row.quarter} style={[s.historyRow, i === 0 && s.latest]}>
                  <Text style={s.historyPeriod}>{dateLabel(row.quarter)}</Text>
                  <Text style={s.historyNumber}>{fmt(row.subscriptions)}</Text>
                </View>
              ))}
            </View>
          </>}
          {tab === 'settings' && <>
            <View style={s.panel}>
              <Text style={s.h2}>Connecter FastAPI</Text>
              <Text style={s.paragraph}>Actualisez la prévision, la version du modèle et l’historique depuis le serveur.</Text>
              <Text style={s.inputLabel}>Adresse du service</Text>
              <TextInput accessibilityLabel="Adresse du service" value={url} onChangeText={setUrl} autoCapitalize="none" autoCorrect={false} keyboardType="url" style={s.input} placeholder="https://service.example" />
              <Text style={s.inputLabel}>Clé d’accès</Text>
              <TextInput accessibilityLabel="Clé d'accès" value={key} onChangeText={setKey} autoCapitalize="none" autoCorrect={false} secureTextEntry style={s.input} placeholder="Saisir la clé" />
              <Text style={s.caption}>La clé reste dans cette session. La connexion distante exige HTTPS.</Text>
              <Pressable accessibilityRole="button" onPress={connect} disabled={loading || !key.trim()} style={[s.button, (loading || !key.trim()) && s.disabled]}>
                {loading ? <ActivityIndicator color="#fff" /> : <Text style={s.buttonText}>Vérifier et actualiser</Text>}
              </Pressable>
              {!!error && <Text style={s.error} accessibilityRole="alert">{error}</Text>}
            </View>
            <View style={s.panel}>
              <Text style={s.h2}>Connexion de démonstration</Text>
              <Text style={s.paragraph}>Sur Android, avec adb reverse, utilisez http://127.0.0.1:8000. L’émulateur peut également joindre le PC à l’adresse http://10.0.2.2:8000.</Text>
              <Text style={s.caption}>Sans serveur, la copie locale permet de consulter la prévision déjà sauvegardée.</Text>
              <Pressable accessibilityRole="button" onPress={clearSession} style={s.secondaryButton}><Text style={s.secondaryText}>Revenir à la copie locale</Text></Pressable>
            </View>
          </>}
          <Text style={s.footer}>ANRT · data.gov.ma · Licence ODbL{'\n'}Bande indicative fondée sur les erreurs historiques.</Text>
        </ScrollView>
        <View style={s.navigation}>
          {tabs.map(([name, label]) => (
            <Pressable accessibilityRole="tab" accessibilityState={{ selected: tab === name }} key={name} onPress={() => setTab(name)} style={[s.tab, tab === name && s.selected]}>
              <View style={[s.tabIndicator, tab === name && { backgroundColor: palette.green }]} />
              <Text style={[s.tabLabel, tab === name && { color: palette.green, fontWeight: 'bold' }]}>{label}</Text>
            </Pressable>
          ))}
        </View>
      </View>
    </SafeAreaView>
  );
}

const s = StyleSheet.create({
  safe: { flex: 1, backgroundColor: palette.navy },
  shell: { flex: 1, width: '100%', maxWidth: 600, alignSelf: 'center', backgroundColor: palette.paper },
  header: { backgroundColor: palette.navy, paddingHorizontal: 23, paddingTop: 22, paddingBottom: 24 },
  rowBetween: { flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center' },
  brand: { color: 'white', fontSize: 25, fontWeight: 'bold', letterSpacing: -0.9 },
  eyebrow: { color: '#aac3c7', fontSize: 9, marginTop: 4, letterSpacing: 1.8 },
  status: { flexDirection: 'row', alignItems: 'center', paddingVertical: 7, paddingHorizontal: 10, borderRadius: 18, backgroundColor: '#244650' },
  dot: { width: 7, height: 7, borderRadius: 5, marginRight: 5 },
  statusText: { color: '#e6f6f2', fontSize: 10 },
  sectionTitle: { color: '#fff', fontSize: 27, letterSpacing: -0.8, fontWeight: '600', marginTop: 23 },
  scroll: { flex: 1 }, page: { paddingHorizontal: 18, paddingTop: 18, paddingBottom: 20 },
  hero: { backgroundColor: palette.green, padding: 21, borderRadius: 15, marginBottom: 13 },
  heroKicker: { color: '#d3f6e8', fontSize: 10, letterSpacing: 1.5, fontWeight: '600' },
  valueRow: { flexDirection: 'row', alignItems: 'baseline', marginTop: 10 },
  big: { fontSize: 47, color: 'white', fontWeight: '700', letterSpacing: -2 },
  unit: { fontSize: 19, color: '#e6f6ef', marginLeft: 8, fontWeight: '500' },
  heroSubtitle: { color: '#e8f5f2', fontSize: 13, marginTop: 2 },
  heroLine: { height: 1, backgroundColor: '#54a994', marginTop: 19, marginBottom: 13 },
  heroBand: { color: '#fff', fontWeight: '600', fontSize: 13 },
  heroMeta: { color: '#d6eee8', fontSize: 10, marginTop: 8, lineHeight: 17 },
  metricsRow: { flexDirection: 'row', gap: 11, marginBottom: 13 },
  metric: { flex: 1, padding: 14, borderRadius: 12, backgroundColor: '#fff', borderWidth: 1, borderColor: palette.border },
  label: { color: palette.muted, fontSize: 10, letterSpacing: 0.5, fontWeight: '600', lineHeight: 14 },
  metricNumber: { color: palette.dark, fontSize: 21, letterSpacing: -0.5, fontWeight: 'bold', marginTop: 6, marginBottom: 4 },
  caption: { color: palette.muted, fontSize: 11, lineHeight: 17 },
  panel: { padding: 17, borderRadius: 12, backgroundColor: '#fff', borderWidth: 1, borderColor: palette.border, marginBottom: 13 },
  h2: { fontSize: 16, color: palette.dark, fontWeight: 'bold', letterSpacing: -0.2 },
  paragraph: { color: palette.muted, fontSize: 13, lineHeight: 20, marginVertical: 10 },
  chart: { flexDirection: 'row', height: 100, marginTop: 18 },
  axis: { width: 25, justifyContent: 'space-between' },
  tick: { fontSize: 10, color: palette.muted, lineHeight: 11 },
  chartContent: { flex: 1, position: 'relative' },
  gridLine: { position: 'absolute', top: 0, left: 0, right: 0, height: 1, backgroundColor: palette.border },
  barRow: { flexDirection: 'row', height: '100%', alignItems: 'flex-end' },
  barSlot: { flex: 1, height: '100%', justifyContent: 'flex-end', alignItems: 'center' },
  bar: { width: '65%', borderTopLeftRadius: 3, borderTopRightRadius: 3 },
  xAxis: { flexDirection: 'row', marginLeft: 25, marginTop: 7 },
  xTick: { flex: 1, textAlign: 'center', color: palette.muted, fontSize: 9, lineHeight: 13 },
  historyRow: { flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between', borderBottomWidth: 1, borderBottomColor: palette.border, paddingVertical: 12 },
  latest: { backgroundColor: '#e9f6f2', paddingHorizontal: 7, borderRadius: 6 },
  historyPeriod: { color: palette.muted, fontSize: 13 }, historyNumber: { color: palette.dark, fontWeight: '600', fontSize: 14 },
  inputLabel: { color: palette.dark, fontWeight: '600', fontSize: 13, marginTop: 8, marginBottom: 7 },
  input: { backgroundColor: palette.paper, borderWidth: 1, borderColor: palette.border, borderRadius: 8, padding: 12, fontSize: 13, color: palette.dark, marginBottom: 14 },
  button: { backgroundColor: palette.green, borderRadius: 9, paddingVertical: 15, marginTop: 12, minHeight: 47, justifyContent: 'center' },
  buttonText: { color: 'white', fontSize: 14, fontWeight: '600', textAlign: 'center' },
  secondaryButton: { paddingVertical: 13, marginTop: 12, borderWidth: 1, borderColor: palette.border, borderRadius: 9 },
  secondaryText: { color: palette.green, textAlign: 'center', fontWeight: '600', fontSize: 13 },
  disabled: { opacity: 0.55 }, error: { color: '#a43c27', backgroundColor: '#fff0e8', padding: 12, borderRadius: 7, fontSize: 12, marginTop: 12 },
  footer: { color: palette.muted, fontSize: 10, lineHeight: 15, textAlign: 'center', marginTop: 5 },
  navigation: { flexDirection: 'row', backgroundColor: '#fff', borderTopWidth: 1, borderColor: palette.border, paddingHorizontal: 8, paddingBottom: 9, paddingTop: 3 },
  tab: { flex: 1, alignItems: 'center', justifyContent: 'center', paddingTop: 4, paddingBottom: 7 },
  selected: { backgroundColor: '#eef7f3', borderRadius: 9 },
  tabIndicator: { height: 3, width: 24, borderRadius: 2, backgroundColor: 'transparent', marginBottom: 7 },
  tabLabel: { color: palette.muted, fontSize: 12, fontWeight: '500' },
});

