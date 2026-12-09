"""API de prédiction du churn (démonstration de serving, jour 2).

  * modèle : registry MLflow, alias `champion` (models:/shopflow_churn@champion)
  * features : Feast online store -> EXACTEMENT les mêmes définitions qu'à l'entraînement
  * supervision, deux signaux complémentaires :
      - métriques Prometheus sur /metrics : COMBIEN et À QUELLE VITESSE (agrégats)
      - traces OpenTelemetry exportées vers Jaeger : OÙ part le temps d'UNE requête
        (span HTTP -> feast.get_online_features -> features.check -> model.predict_proba)

    POST /predict        {"customer_id": "C000123"}
    POST /reload         recharge le champion après une nouvelle promotion
    GET  /health         état du service et version servie

Démo « prédiction lente » : CHAOS_FEAST_LATENCY_MS=300 docker compose ... up -d churn-api
puis retrouver dans Jaeger l'étape responsable (la trace le montre, la métrique non).
"""
from __future__ import annotations

import os
import time

import mlflow
from fastapi import FastAPI, HTTPException
from fastapi.responses import PlainTextResponse
from prometheus_client import CONTENT_TYPE_LATEST, Counter, Gauge, Histogram, generate_latest
from pydantic import BaseModel

from fe_lib import feast_export

MODEL_URI = os.getenv("MODEL_URI", "models:/shopflow_churn@champion")
CHAOS_MS = int(os.getenv("CHAOS_FEAST_LATENCY_MS", "0") or 0)

PRED = Counter("churn_predictions_total", "Prédictions servies", ["status"])
LAT = Histogram("churn_prediction_latency_seconds", "Latence de bout en bout (features + modèle)",
                buckets=(0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1, 2.5))
SCORE = Histogram("churn_score", "Distribution des scores servis (dérive)", buckets=[i / 10 for i in range(11)])
VERSION = Gauge("churn_model_version", "Version du registry actuellement servie")
MISSING = Counter("churn_missing_features_total", "Features absentes de l'online store (valeurs nulles)")

app = FastAPI(title="ShopFlow churn API")
state: dict = {"model": None, "version": None}


# ------------------------------------------------------------------ OpenTelemetry (facultatif)
class _NoSpan:
    """Remplaçant neutre si OpenTelemetry est absent ou désactivé : l'API fonctionne à l'identique."""
    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def set_attribute(self, *a, **k):
        pass

    def get_span_context(self):
        return None


class _NoTracer:
    def start_as_current_span(self, *a, **k):
        return _NoSpan()


def _setup_tracing():
    """SDK OpenTelemetry : ressource (service.name), exporteur OTLP/HTTP, instrumentation FastAPI.

    Configuration par variables d'environnement standard (OTEL_SERVICE_NAME,
    OTEL_EXPORTER_OTLP_ENDPOINT, OTEL_TRACES_SAMPLER) : le code ne connaît pas Jaeger.
    """
    if not os.getenv("OTEL_EXPORTER_OTLP_ENDPOINT"):
        return _NoTracer()
    try:
        from opentelemetry import trace
        from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
        from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor
        from opentelemetry.sdk.resources import Resource
        from opentelemetry.sdk.trace import TracerProvider
        from opentelemetry.sdk.trace.export import BatchSpanProcessor
    except ImportError as exc:
        print(f"[serving] OpenTelemetry indisponible ({exc}) : traces désactivées")
        return _NoTracer()
    provider = TracerProvider(resource=Resource.create({"service.version": "1", "deployment.environment": "lab"}))
    provider.add_span_processor(BatchSpanProcessor(OTLPSpanExporter()))   # endpoint lu dans l'environnement
    trace.set_tracer_provider(provider)
    FastAPIInstrumentor.instrument_app(app, excluded_urls="metrics,health")   # pas de bruit des sondes
    return trace.get_tracer("shopflow.churn")


tracer = _setup_tracing()


def _trace_id(span) -> str | None:
    ctx = span.get_span_context()
    return format(ctx.trace_id, "032x") if ctx is not None and ctx.trace_id else None


# ------------------------------------------------------------------ Modèle
def load_model() -> None:
    from mlflow import MlflowClient

    with tracer.start_as_current_span("model.load") as span:
        span.set_attribute("model.uri", MODEL_URI)
        state["model"] = mlflow.sklearn.load_model(MODEL_URI)     # registry MLflow + artefact S3 (SeaweedFS)
        try:
            mv = MlflowClient().get_model_version_by_alias("shopflow_churn", "champion")
            state["version"] = int(mv.version)
            VERSION.set(state["version"])
        except Exception:  # noqa: BLE001
            state["version"] = None
        span.set_attribute("model.version", str(state["version"]))


@app.on_event("startup")
def startup() -> None:
    try:
        load_model()
    except Exception as exc:  # noqa: BLE001 - pas encore de champion : le service démarre quand même
        print(f"[serving] aucun modèle chargé ({exc}) : appeler /reload après la promotion")


class Request(BaseModel):
    customer_id: str


@app.post("/predict")
def predict(req: Request) -> dict:
    if state["model"] is None:
        PRED.labels("no_model").inc()
        raise HTTPException(503, "Aucun modèle champion chargé : POST /reload")
    t0 = time.time()
    with tracer.start_as_current_span("churn.predict") as root:
        root.set_attribute("customer.id", req.customer_id)          # pseudonyme, jamais d'email en clair
        root.set_attribute("model.version", str(state["version"]))

        with tracer.start_as_current_span("feast.get_online_features") as span:
            if CHAOS_MS:
                time.sleep(CHAOS_MS / 1000)                              # panne simulée du feature store
                span.set_attribute("chaos.latency_ms", CHAOS_MS)
            feats = feast_export.online([req.customer_id])
            span.set_attribute("feast.n_features", feats.shape[1] - 1)

        with tracer.start_as_current_span("features.check") as span:
            missing = int(feats.drop(columns=["customer_id"]).isna().sum().sum())
            span.set_attribute("features.missing", missing)
            if missing:
                MISSING.inc(missing)
            if feats.drop(columns=["customer_id"]).isna().all(axis=1).iloc[0]:
                PRED.labels("unknown_customer").inc()
                span.set_attribute("error.type", "unknown_customer")
                raise HTTPException(404, f"Aucune feature en ligne pour {req.customer_id} (materialize ?)")

        with tracer.start_as_current_span("model.predict_proba") as span:
            score = float(state["model"].predict_proba(feats)[:, 1][0])
            span.set_attribute("churn.score", round(score, 4))

        trace_id = _trace_id(root)
    LAT.observe(time.time() - t0)
    SCORE.observe(score)
    PRED.labels("ok").inc()
    return {"customer_id": req.customer_id, "churn_score": round(score, 4),
            "model_version": state["version"], "missing_features": missing,
            "trace_id": trace_id}                                       # à coller dans la recherche Jaeger


@app.post("/reload")
def reload() -> dict:
    try:
        load_model()
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(503, f"Chargement impossible : {exc}") from exc
    return {"loaded": MODEL_URI, "version": state["version"]}


@app.get("/health")
def health() -> dict:
    return {"status": "ok" if state["model"] is not None else "no_model", "model_version": state["version"],
            "tracing": not isinstance(tracer, _NoTracer)}


@app.get("/metrics")
def metrics() -> PlainTextResponse:
    return PlainTextResponse(generate_latest(), media_type=CONTENT_TYPE_LATEST)
