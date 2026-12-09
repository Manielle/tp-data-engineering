"""Crée (ou met à jour) le tableau de bord Grafana « ShopFlow – FinOps (brief C) ».

Destinataire : la DSI. Quatre questions, six panneaux :
  combien coûte le pipeline ? l'optimisation tient-elle l'objectif de -30 % ?
  la donnée est-elle toujours fraîche ? la qualité est-elle préservée ?

Usage : python projet_brief_c/build_dashboard_finops.py
Écrit aussi l'export JSON dans projet_brief_c/dashboard_finops.json (livrable TP5).
"""
from __future__ import annotations

import base64
import json
import urllib.request
from pathlib import Path

GRAFANA = "http://localhost:3000"
AUTH = "Basic " + base64.b64encode(b"admin:admin").decode()
DS = {"type": "prometheus", "uid": "prometheus"}
UID = "shopflow-finops"


def target(expr: str, legend: str = "", ref: str = "A", instant: bool = True) -> dict:
    return {"datasource": DS, "expr": expr, "legendFormat": legend, "refId": ref,
            "instant": instant, "range": not instant}


def stat(pid, title, expr, x, y, unit="short", steps=None, desc="", w=6, h=5, decimals=None):
    p = {"id": pid, "type": "stat", "title": title, "description": desc, "datasource": DS,
         "gridPos": {"x": x, "y": y, "w": w, "h": h}, "targets": [target(expr)],
         "options": {"reduceOptions": {"calcs": ["lastNotNull"]}, "colorMode": "background",
                     "graphMode": "none", "textMode": "value"},
         "fieldConfig": {"defaults": {"unit": unit, "thresholds": {
             "mode": "absolute", "steps": steps or [{"color": "green", "value": None}]}},
             "overrides": []}}
    if decimals is not None:
        p["fieldConfig"]["defaults"]["decimals"] = decimals
    return p


def bars(pid, title, expr, legend, x, y, unit="short", steps=None, desc="", w=12, h=8):
    return {"id": pid, "type": "bargauge", "title": title, "description": desc, "datasource": DS,
            "gridPos": {"x": x, "y": y, "w": w, "h": h}, "targets": [target(expr, legend)],
            "options": {"reduceOptions": {"calcs": ["lastNotNull"]}, "orientation": "horizontal",
                        "displayMode": "gradient", "showUnfilled": True},
            "fieldConfig": {"defaults": {"unit": unit, "min": 0, "thresholds": {
                "mode": "absolute", "steps": steps or [{"color": "blue", "value": None}]}},
                "overrides": []}}


G, O, R = "green", "orange", "red"
panels = [
    stat(1, "Coût du run de production (cœurs-secondes)",
         'max(shopflow_spark_core_seconds{profile="equilibre"})', 0, 0,
         steps=[{"color": G, "value": None}, {"color": O, "value": 250}, {"color": R, "value": 400}],
         desc="Cœurs réservés x durée du dernier job Spark du pipeline (profil equilibre). "
              "Budget : 250 cœurs-secondes (seuil de l'alerte)."),
    stat(2, "Gain vs configuration de référence",
         '1 - max(shopflow_spark_core_seconds{profile="equilibre"}) '
         '/ max(shopflow_spark_core_seconds{profile="sous_dimensionne"})', 6, 0,
         unit="percentunit", decimals=0,
         steps=[{"color": R, "value": None}, {"color": O, "value": 0.2}, {"color": G, "value": 0.3}],
         desc="Objectif du brief : au moins -30 % de cœurs-secondes par rapport à sous_dimensionne."),
    stat(3, "Âge de la gold",
         'time() - max(shopflow_spark_last_success_timestamp_seconds{profile="equilibre"})', 12, 0,
         unit="s", steps=[{"color": G, "value": None}, {"color": O, "value": 86400},
                          {"color": R, "value": 93600}],
         desc="Garde-fou : réduire le coût ne doit pas dégrader la fraîcheur (SLA 26 h)."),
    stat(4, "Contrôle qualité le plus dégradé",
         "min(shopflow_quality_ratio_ok)", 18, 0, unit="percentunit", decimals=1,
         steps=[{"color": R, "value": None}, {"color": O, "value": 0.95}, {"color": G, "value": 0.98}],
         desc="Garde-fou : l'optimisation ne doit pas dégrader la qualité."),
    bars(5, "Coût par profil (cœurs-secondes, plus bas = mieux)",
         "max by (profile) (shopflow_spark_core_seconds)", "{{profile}}", 0, 5,
         desc="Même job, même données, quatre configurations de ressources."),
    bars(6, "Efficacité par profil (commandes / cœur-seconde, plus haut = mieux)",
         "max by (profile) (shopflow_spark_rows_per_core_second)", "{{profile}}", 12, 5,
         steps=[{"color": "purple", "value": None}]),
]

dashboard = {
    "uid": UID, "title": "ShopFlow – FinOps (brief C)", "tags": ["shopflow", "finops", "projet"],
    "timezone": "browser", "schemaVersion": 41, "refresh": "30s",
    "time": {"from": "now-6h", "to": "now"}, "panels": panels,
    "description": "Coût du pipeline Spark en cœurs-secondes, gain d'optimisation et garde-fous.",
}


def api(method: str, path: str, body: dict | None = None) -> dict:
    req = urllib.request.Request(f"{GRAFANA}{path}", method=method,
                                 data=json.dumps(body).encode() if body is not None else None,
                                 headers={"Authorization": AUTH, "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=15) as r:
        return json.load(r)


if __name__ == "__main__":
    res = api("POST", "/api/dashboards/db", {"dashboard": dashboard, "overwrite": True})
    print("Tableau de bord :", GRAFANA + res["url"])
    exported = api("GET", f"/api/dashboards/uid/{UID}")["dashboard"]
    out = Path(__file__).with_name("dashboard_finops.json")
    out.write_text(json.dumps(exported, ensure_ascii=False, indent=2), encoding="utf-8")
    print("Export JSON :", out)
