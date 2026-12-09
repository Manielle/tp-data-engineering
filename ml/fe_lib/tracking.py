"""MLflow : tracer, documenter (curating) et promouvoir les modèles et les features.

Serveur de suivi : http://mlflow:5000 (artefacts stockés dans SeaweedFS via le serveur :
les postes n'ont besoin d'aucun identifiant S3).
"""
from __future__ import annotations

import json
import os
from datetime import datetime

import pandas as pd

MODEL_NAME = "shopflow_churn"


def setup(experiment: str = "shopflow-churn") -> None:
    import mlflow

    mlflow.set_tracking_uri(os.getenv("MLFLOW_TRACKING_URI", "http://mlflow:5000"))
    mlflow.set_experiment(experiment)


def log_dataset(df: pd.DataFrame, name: str, context: str, target: str = "churn") -> None:
    """Trace QUEL jeu de données a servi (empreinte, schéma, nb de lignes) : reproductibilité."""
    import mlflow

    ds = mlflow.data.from_pandas(df, name=name, targets=target if target in df else None)
    mlflow.log_input(ds, context=context)
    if "snapshot_date" in df:
        mlflow.log_param(f"{context}_snapshots",
                         f"{df['snapshot_date'].min():%Y-%m-%d}..{df['snapshot_date'].max():%Y-%m-%d}")
    mlflow.log_param(f"{context}_rows", len(df))


FAMILIES = [
    ("recency_", "RFM", "jours depuis la dernière commande payée avant le snapshot"),
    ("frequency_", "RFM", "nb de commandes payées sur la fenêtre"),
    ("monetary_", "RFM", "montant payé sur la fenêtre"),
    ("spend_lag_", "Temporelle (lag)", "montant payé du mois m-k"),
    ("spend_rolling", "Temporelle (fenêtre)", "statistique glissante des 3 derniers mois"),
    ("gap_", "Temporelle", "intervalles entre commandes"),
    ("kw_", "Texte", "nb d'avis contenant un mot-clé négatif (90 j)"),
    ("rating", "Texte / avis", "notes laissées par le client"),
    ("last_review", "Texte", "dernier avis (TF-IDF + SVD dans le pipeline)"),
    ("snapshot_month", "Calendaire", "mois du snapshot"),
    ("is_q4", "Calendaire", "snapshot au 4e trimestre"),
    ("holiday", "Calendaire", "commandes passées un jour férié (90 j)"),
    ("weekend", "Calendaire", "part des commandes le week-end (90 j)"),
    ("acquisition_campaign", "Catégorielle forte cardinalité", "campagne d'acquisition (target encoding cross-fitté)"),
    ("postal_prefix", "Catégorielle forte cardinalité", "département"),
]


def feature_catalog(columns: list[str], owner: str = "équipe data ShopFlow") -> pd.DataFrame:
    """Fiche de features : famille, définition, règle point-in-time, propriétaire (curating)."""
    rows = []
    for c in columns:
        fam, desc = "Indicateur métier / interaction", "voir fe_lib/features.py"
        for prefix, f, d in FAMILIES:
            if c.startswith(prefix):
                fam, desc = f, d
                break
        rows.append({"feature": c, "famille": fam, "definition": desc,
                     "point_in_time": "calculée sur les événements < snapshot_date",
                     "source": "orders / reviews / customers (silver)", "proprietaire": owner})
    return pd.DataFrame(rows)


def catalog_markdown(features: list[str]) -> str:
    cat = feature_catalog(features)
    lines = ["# Fiche de features", "", "| " + " | ".join(cat.columns) + " |",
             "|" + "---|" * len(cat.columns)]
    lines += ["| " + " | ".join(str(v) for v in row) + " |" for row in cat.itertuples(index=False)]
    return "\n".join(lines)


def model_card(name: str, metrics: dict, features: list[str], train_desc: str, notes: str = "") -> str:
    """Model card minimale (Mitchell et al., 2019) : usage prévu, données, performance, limites, éthique."""
    m = "\n".join(f"| {k} | {v:.4f} |" for k, v in metrics.items())
    return f"""# Model card : {name}

*Générée le {datetime.now():%Y-%m-%d %H:%M}*

## Usage prévu
Score de risque de départ (aucune commande payée dans les 60 jours) pour prioriser les actions de
rétention. **Hors usage** : décision automatique défavorable à un client, tarification individuelle.

## Données
{train_desc}
Données pseudonymisées (aucun identifiant direct). Découpage temporel train / validation / test.

## Performance
| métrique | valeur |
|---|---|
{m}

## Features ({len(features)})
{", ".join(features[:40])}{" ..." if len(features) > 40 else ""}

## Limites et risques
- Population : clients actifs sur 90 jours ; les nouveaux clients sont hors périmètre.
- Dérive attendue : saisonnalité (T4), nouvelles campagnes d'acquisition inconnues à l'entraînement.
- Les clients sans consentement marketing ne doivent pas être ciblés par une action commerciale.

## Explicabilité
Explications globales (SHAP bar / beeswarm) et locales (waterfall, LIME) jointes au run MLflow.
{notes}
"""


def log_model_with_docs(pipe, X_example: pd.DataFrame, metrics: dict, features: list[str],
                        train_desc: str, figures: dict | None = None):
    """Log du pipeline complet + fiche de features + model card + figures. Retourne le ModelInfo."""
    import mlflow

    for k, v in metrics.items():
        mlflow.log_metric(k, float(v))
    mlflow.log_text(catalog_markdown(features), "docs/feature_catalog.md")
    mlflow.log_dict({"features": features}, "docs/features.json")
    mlflow.log_text(model_card(MODEL_NAME, metrics, features, train_desc), "docs/model_card.md")
    for name, fig in (figures or {}).items():
        mlflow.log_figure(fig, f"explain/{name}.png")
    # code_paths : le code de fe_lib (transformateurs maison) voyage AVEC le modèle -> rechargeable partout
    info = mlflow.sklearn.log_model(pipe, name="model", input_example=X_example.head(5),
                                    code_paths=[os.path.dirname(os.path.abspath(__file__))])
    return info


def register_and_promote(model_uri: str, metric: str = "test_auc", alias: str = "champion",
                         min_gain: float = 0.0) -> dict:
    """Enregistre une version dans le registry et ne la promeut que si elle bat le champion actuel.

    C'est une « porte de qualité » : aucun modèle n'arrive en production sans comparaison chiffrée.
    """
    import mlflow
    from mlflow import MlflowClient

    client = MlflowClient()
    mv = mlflow.register_model(model_uri, MODEL_NAME)
    new_val = client.get_run(mv.run_id).data.metrics.get(metric)
    try:
        champ = client.get_model_version_by_alias(MODEL_NAME, alias)
        champ_val = client.get_run(champ.run_id).data.metrics.get(metric, float("-inf"))
    except Exception:  # noqa: BLE001 - pas encore de champion
        champ, champ_val = None, float("-inf")
    promoted = new_val is not None and new_val >= champ_val + min_gain
    if promoted:
        client.set_registered_model_alias(MODEL_NAME, alias, mv.version)
    client.set_model_version_tag(MODEL_NAME, mv.version, "validation",
                                 f"{metric}={new_val} vs champion={champ_val}")
    return {"version": mv.version, metric: new_val, "champion_precedent": champ_val, "promu": promoted}


def save_json(obj, path: str) -> None:
    with open(path, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=2, default=str)
