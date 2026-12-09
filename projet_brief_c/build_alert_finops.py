"""Crée l'alerte Grafana du brief C et son point de contact fictif, puis l'exporte en YAML.

Règle : le dernier run de production coûte plus de BUDGET cœurs-secondes.
Gravité warning (convention du cours : critical = astreinte jour et nuit, warning = ticket en
heures ouvrées, info = rapport hebdomadaire) : un dépassement de budget n'est pas une panne,
il ne doit RÉVEILLER personne. La DSI le traite le lendemain, en heures ouvrées.

Usage : python projet_brief_c/build_alert_finops.py
"""
from __future__ import annotations

import base64
import json
import urllib.error
import urllib.request
from pathlib import Path

GRAFANA = "http://localhost:3000"
AUTH = "Basic " + base64.b64encode(b"admin:admin").decode()
HEADERS = {"Authorization": AUTH, "Content-Type": "application/json",
           "X-Disable-Provenance": "true"}          # règle modifiable ensuite dans l'UI
RULE_UID = "shopflow-finops-budget"
RECEIVER = "DSI FinOps (fictif)"
BUDGET = 250                                         # cœurs-secondes par run de production


def api(method: str, path: str, body=None, raw: bool = False):
    req = urllib.request.Request(f"{GRAFANA}{path}", method=method, headers=HEADERS,
                                 data=json.dumps(body).encode() if body is not None else None)
    with urllib.request.urlopen(req, timeout=15) as r:
        data = r.read()
        return data.decode() if raw else (json.loads(data) if data else {})


def folder_uid() -> str:
    folders = api("GET", "/api/folders")
    for f in folders:
        if f["title"] == "DE-LAB":
            return f["uid"]
    return api("POST", "/api/folders", {"title": "DE-LAB"})["uid"]


contact_point = {
    "name": RECEIVER, "type": "email",
    "settings": {"addresses": "dsi-finops@shopflow.example", "singleEmail": True},
}

rule = {
    "uid": RULE_UID,
    "title": "ShopFlow : coût du pipeline au-dessus du budget",
    "ruleGroup": "finops",
    "condition": "C",
    "for": "5m",
    "noDataState": "OK",
    "execErrState": "Error",
    "labels": {"severity": "warning", "team": "finops"},
    "annotations": {
        "summary": f"Le dernier run de production a coûté plus de {BUDGET} cœurs-secondes",
        "description": "Coût = cœurs réservés x durée du job Spark (profil equilibre). "
                       "Causes probables : volume en hausse, profil modifié, data skew, retries. "
                       "Voir le tableau de bord ShopFlow – FinOps.",
        "runbook_url": "projet_brief_c/README.md",
    },
    "data": [
        {"refId": "A", "relativeTimeRange": {"from": 600, "to": 0}, "datasourceUid": "prometheus",
         "model": {"refId": "A", "instant": True,
                   "expr": 'max(shopflow_spark_core_seconds{profile="equilibre"})'}},
        {"refId": "C", "datasourceUid": "__expr__",
         "model": {"refId": "C", "type": "threshold", "expression": "A",
                   "conditions": [{"evaluator": {"type": "gt", "params": [BUDGET]}}]}},
    ],
    "notification_settings": {"receiver": RECEIVER},
}

if __name__ == "__main__":
    existing = [c["name"] for c in api("GET", "/api/v1/provisioning/contact-points")]
    if RECEIVER not in existing:
        api("POST", "/api/v1/provisioning/contact-points", contact_point)
    rule["folderUID"] = folder_uid()
    try:
        api("PUT", f"/api/v1/provisioning/alert-rules/{RULE_UID}", rule)
    except urllib.error.HTTPError as exc:
        if exc.code != 404:
            raise
        api("POST", "/api/v1/provisioning/alert-rules", rule)
    exported = api("GET", f"/api/v1/provisioning/alert-rules/{RULE_UID}/export?format=yaml", raw=True)
    out = Path(__file__).with_name("alerte_finops.yaml")
    out.write_text(exported, encoding="utf-8")
    print("Alerte créée :", GRAFANA + "/alerting/list")
    print("Export :", out)
