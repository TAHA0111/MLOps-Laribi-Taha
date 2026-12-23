"""Prototype du TP11 : charge le modèle local. L'application Django utilise l'API séparée."""
from flask import Flask, render_template_string

from maroc_connect.serving import forecast, load_bundle

app = Flask(__name__)
bundle = load_bundle()


@app.get("/")
def index():
    return render_template_string("""<!doctype html><html lang="fr"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Maroc Connect · Prototype Flask</title><body style="font:18px system-ui;background:#f1f6f4;color:#183c40;padding:8%"><p>MAROC CONNECT · PROTOTYPE FLASK</p><h1>{{ value.quarter }} : {{ '{:,.0f}'.format(value.subscriptions).replace(',', ' ') }} abonnements</h1><p>Référence : {{ value.model_kind }} · Données arrêtées à {{ value.as_of }}.</p><p>{{ value.interval_note }}</p><small>Source ANRT / data.gov.ma · ODbL. Ce prototype charge le modèle dans le site.</small></body></html>""", value=forecast(bundle))
