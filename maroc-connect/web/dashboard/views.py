import os

import httpx
from django.http import JsonResponse
from django.shortcuts import render
from django.views.decorators.http import require_http_methods

from dashboard.models import ForecastRecord


def health(request):
    return JsonResponse({"status": "alive"})


@require_http_methods(["GET", "POST"])
def index(request):
    context = {"error": None}
    try:
        with httpx.Client(base_url=os.environ.get("API_URL", "http://127.0.0.1:8000"), timeout=8,
                          headers={"X-API-Key": os.environ.get("API_KEY", "")}) as client:
            response = client.get("/v1/model-info")
            response.raise_for_status()
            info = response.json()
            response = client.get("/v1/history")
            response.raise_for_status()
            history = response.json()
            response = client.post("/v1/predict", json={"as_of": info["last_quarter"]})
            response.raise_for_status()
            prediction = response.json()
        if request.method == "POST":
            ForecastRecord.objects.get_or_create(request_id=prediction["request_id"], defaults={
                "quarter": prediction["quarter"], "subscriptions": prediction["subscriptions"], "model_version": prediction["model_version"]})
        values = [r["subscriptions"] for r in history]
        minimum, maximum = 0, max(max(values), prediction["upper"]) * 1.08
        def x(i):
            return 65 + i * 850 / len(values)

        def y(v):
            return 275 - (v - minimum) / (maximum - minimum) * 235
        points = " ".join(f"{x(i):.1f},{y(v):.1f}" for i, v in enumerate(values))
        last_x, next_x = x(len(values) - 1), x(len(values))
        context.update({"info": info, "prediction": prediction, "history": history[-8:][::-1],
            "points": points, "area": f"65,275 {points} {last_x:.1f},275", "last_x": last_x,
            "last_y": y(values[-1]), "next_x": next_x, "next_y": y(prediction["subscriptions"]),
            "band_top": y(prediction["upper"]), "band_height": y(prediction["lower"]) - y(prediction["upper"]),
            "forecast_m": f"{prediction['subscriptions'] / 1e6:.2f}".replace(".", ","),
            "last_m": f"{values[-1] / 1e6:.2f}".replace(".", ","),
            "growth": f"{(prediction['subscriptions'] / values[-1] - 1) * 100:+.1f}".replace(".", ","),
            "mae_k": f"{info['metrics']['mae'] / 1000:.0f}",
            "ticks": [{"y": y(n * 1e6), "label": n} for n in [0, 10, 20, 30, 40]],
            "labels": [{"x": x(i), "label": history[i]["quarter"][:4]} for i in range(0, len(history), 16)],
            "records": ForecastRecord.objects.order_by("-created_at")[:5]})
    except (httpx.HTTPError, KeyError, ValueError):
        context["error"] = "Le service de prévision est momentanément indisponible. Réessayez dans quelques instants."
    return render(request, "dashboard.html", context)
