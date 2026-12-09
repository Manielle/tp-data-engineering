"""Recette du module Feature engineering & explicabilité (à lancer AVANT le jour 1).

    docker compose -f docker-compose.yml -f docker-compose.ml.yml exec jupyter \
        bash -c "python /workspace/ml/scripts/smoke_test_ml.py"         # ~1 min : composants
    ... bash -c "python /workspace/ml/scripts/smoke_test_ml.py --full"  # ~5-10 min : chaîne complète
    (forme bash -c : Git Bash sous Windows ne réécrit pas le chemin /workspace/...)

Le mode --full déroule la chaîne du TP FE-5 : données -> features -> modèle -> MLflow (artefacts dans
SeaweedFS) -> registry + alias -> Feast (apply, historique, materialize, online) -> API -> Prometheus.
"""
from __future__ import annotations

import os as _os, sys as _sys
if not _os.path.exists("/workspace/ml"):
    _sys.exit("Ce script se lance DANS le conteneur (réseau Docker et dépendances), pas sur le poste :\n"
              "    docker compose -f docker-compose.yml -f docker-compose.ml.yml exec jupyter bash -c \"python /workspace/ml/scripts/smoke_test_ml.py [--full]\"")

import os
import subprocess
import sys
import tempfile
import time
import warnings
from datetime import datetime, timezone

import requests

warnings.filterwarnings("ignore")
FULL = "--full" in sys.argv
RESULTS = []
MLFLOW = os.getenv("MLFLOW_TRACKING_URI", "http://mlflow:5000")


def check(name, hint=""):
    def deco(fn):
        t0 = time.time()
        try:
            detail = fn() or ""
            RESULTS.append((name, True))
            print(f"  OK  {name} {detail} ({time.time() - t0:.0f}s)", flush=True)
        except Exception as exc:  # noqa: BLE001
            RESULTS.append((name, False))
            print(f"  KO  {name} : {exc}\n      piste : {hint}", flush=True)
        return fn
    return deco


print("\n=== Recette module 2 : composants ===")


@check("Bibliothèques (sklearn, shap, lime, mlflow, feast)", "reconstruire l'image : docker compose ... build")
def _():
    import feast, lime, mlflow, shap, sklearn  # noqa: F401
    return f"mlflow {mlflow.__version__}, feast {feast.__version__}, shap {shap.__version__}"


@check("Serveur MLflow joignable", "docker compose logs mlflow (Host refusé ? -> --allowed-hosts)")
def _():
    r = requests.get(f"{MLFLOW}/health", timeout=10)
    r.raise_for_status()
    return r.text.strip()


@check("MLflow : run + artefact stocké dans SeaweedFS puis relu", "logs mlflow / seaweedfs ; bucket 'mlflow'")
def _():
    import mlflow

    mlflow.set_tracking_uri(MLFLOW)
    mlflow.set_experiment("recette")
    with tempfile.TemporaryDirectory() as d, mlflow.start_run(run_name="recette") as run:
        mlflow.log_metric("ok", 1)
        mlflow.log_text("bonjour SeaweedFS", "recette.txt")
        path = mlflow.artifacts.download_artifacts(run_id=run.info.run_id, artifact_path="recette.txt", dst_path=d)
        assert open(path).read() == "bonjour SeaweedFS"
    return "artefact relu"


@check("Prometheus scrape mlflow et churn-api", "config/prometheus/prometheus.yml ; services lancés ?")
def _():
    t = requests.get("http://prometheus:9090/api/v1/targets", timeout=10).json()["data"]["activeTargets"]
    st = {x["labels"]["job"]: x["health"] for x in t}
    down = [j for j in ("mlflow", "churn-api") if st.get(j) != "up"]
    assert not down, f"DOWN : {down}"
    return "UP"


@check("Jaeger joignable + API instrumentée (OpenTelemetry)", "docker compose ... up -d jaeger churn-api ; logs churn-api")
def _():
    requests.get("http://jaeger:16686/api/services", timeout=10).raise_for_status()
    h = requests.get("http://churn-api:8000/health", timeout=10).json()
    assert h.get("tracing") is True, f"traces désactivées dans l'API : {h}"
    return "Jaeger OK, traces actives"


@check("Embeddings pré-calculés présents (facultatif)", "fichier ml/data/review_embeddings.parquet (fourni par le formateur)")
def _():
    from fe_lib.pipeline import EMBEDDINGS_PATH
    if not EMBEDDINGS_PATH.exists():                    # facultatif : avertissement, pas un échec
        return "ABSENT : le notebook 02 sautera la comparaison TF-IDF / embeddings"
    import pandas as pd
    e = pd.read_parquet(EMBEDDINGS_PATH)
    return f"{len(e)} phrases, {e.shape[1] - 1} dimensions"


@check("Grafana : tableau de bord ML provisionné", "scripts/build_dashboards.py ; docker compose restart grafana")
def _():
    r = requests.get("http://grafana:3000/api/search", params={"query": "ML"}, auth=("admin", "admin"), timeout=10)
    assert any(d.get("uid") == "de-lab-ml-serving" for d in r.json())


if FULL:
    print("\n=== Recette module 2 : chaîne complète ===")
    ctx = {}

    @check("Données + cible + features (point-in-time)", "fe_lib/data.py, labels.py, features.py")
    def _():
        from fe_lib import data, features as F, labels as L
        tables = data.load()
        lab = L.build_labels(tables["orders"], tables["customers"], L.snapshot_dates(tables["orders"]))
        df = F.build_training_table(tables, lab)
        ctx.update(tables=tables, lab=lab, df=df, split=L.temporal_split(df))
        return f"{len(df)} lignes, {df['snapshot_date'].nunique()} snapshots, churn {df['churn'].mean():.1%}"

    @check("Pipeline + SHAP + LIME", "fe_lib/pipeline.py, explain.py")
    def _():
        from fe_lib import explain as X, features as F, pipeline as P
        train, valid, test = ctx["split"]
        cols = F.NUMERIC + F.CAT_LOW + F.CAT_HIGH + [F.TEXT]
        pipe = P.build_pipeline("hgb").fit(train[cols], train["churn"])
        sv = X.shap_values(pipe, valid[cols].head(300))
        X.lime_tabular(pipe, train[cols].head(1000), valid[cols].head(1))
        ctx.update(pipe=pipe, cols=cols)
        return f"AUC valid {P.evaluate(pipe, valid[cols], valid['churn'])['auc']:.3f}, SHAP {sv.values.shape}"

    @check("MLflow : modèle documenté + registry + alias champion", "fe_lib/tracking.py")
    def _():
        import mlflow
        from fe_lib import pipeline as P, tracking as T
        T.setup("recette")
        train, valid, test = ctx["split"]
        with mlflow.start_run(run_name="recette_modele"):
            m = {f"test_{k}": v for k, v in P.evaluate(ctx["pipe"], test[ctx["cols"]], test["churn"]).items()}
            info = T.log_model_with_docs(ctx["pipe"], test[ctx["cols"]], m, ctx["cols"], "recette")
        dec = T.register_and_promote(info.model_uri, min_gain=-1.0)   # recette : on force la promotion
        assert dec["promu"], dec
        return f"version {dec['version']} promue"

    @check("Feast : apply + historique point-in-time + materialize + online", "ml/feature_repo ; FEAST_REPO")
    def _():
        from fe_lib import feast_export as FS
        FS.export_features(ctx["df"])
        out = subprocess.run(["feast", "apply"], cwd=FS.REPO, capture_output=True, text=True)
        assert out.returncode == 0, out.stderr[-500:]
        lab = ctx["lab"]
        hist = FS.historical(lab[lab["snapshot_date"] == lab["snapshot_date"].max()].head(50))
        assert hist["recency_days"].notna().any()
        FS.store().materialize(start_date=datetime(2026, 3, 1, tzinfo=timezone.utc),
                               end_date=datetime.now(timezone.utc))
        cid = ctx["df"]["customer_id"].iloc[-1]
        on = FS.online([cid])
        assert on.drop(columns=["customer_id"]).notna().any(axis=None)
        ctx["cid"] = cid
        return f"{len(hist)} lignes historiques, online OK pour {cid}"

    @check("API churn : reload + predict + métriques", "docker compose logs churn-api")
    def _():
        api = "http://churn-api:8000"
        requests.post(f"{api}/reload", timeout=60).raise_for_status()
        r = requests.post(f"{api}/predict", json={"customer_id": ctx["cid"]}, timeout=30)
        r.raise_for_status()
        assert "churn_predictions_total" in requests.get(f"{api}/metrics", timeout=10).text
        return str(r.json())

    @check("Trace de la prédiction visible dans Jaeger", "OTEL_EXPORTER_OTLP_ENDPOINT ; logs jaeger")
    def _():
        time.sleep(6)                                   # BatchSpanProcessor : export toutes les 5 s
        r = requests.get("http://jaeger:16686/api/traces",
                         params={"service": "churn-api", "operation": "churn.predict", "limit": 5}, timeout=10)
        traces = r.json().get("data") or []
        assert traces, "aucune trace churn.predict reçue"
        ops = {s["operationName"] for s in traces[0]["spans"]}
        assert {"feast.get_online_features", "model.predict_proba"} <= ops, ops
        return f"{len(traces)} trace(s), étapes : {sorted(ops)}"

print("\n=== Bilan ===")
ko = [n for n, ok in RESULTS if not ok]
print(f"{len(RESULTS) - len(ko)}/{len(RESULTS)} contrôles OK" + ("" if not ko else f" ; KO : {ko}"))
sys.exit(1 if ko else 0)
