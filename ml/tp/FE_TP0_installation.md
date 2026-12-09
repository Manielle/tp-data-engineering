# TP FE-0 : Démarrer l'environnement ML (J1, 15 min)

```bash
docker compose -f docker-compose.yml -f docker-compose.ml.yml up -d --build \
    postgres seaweedfs mlflow jupyter churn-api jaeger prometheus grafana
```
Mode allégé (postes à 8 Go) : la commande ci-dessus suffit (Jaeger est limité à 384 Mo). Spark et Airflow ne sont pas nécessaires pour ce module.

| Service | URL | Rôle |
|---|---|---|
| JupyterLab | http://localhost:8888 | poste de travail (notebooks `ml/notebooks/`) |
| MLflow | http://localhost:5050 | suivi des expériences, registry de modèles |
| SeaweedFS | http://localhost:9333 | stockage objet S3 des artefacts MLflow |
| API churn | http://localhost:8001/docs | modèle servi (TP FE-5) |
| Grafana | http://localhost:3000 | tableau de bord « ML – Serving du modèle churn » |
| Jaeger | http://localhost:16686 | traces OpenTelemetry de l'API (TP FE-5) |

1. Ouvrez JupyterLab, puis le notebook `01_cible_curating_features.ipynb`. Exécutez la première cellule.
2. Ouvrez MLflow : l'expérience `shopflow-churn` apparaît dès le premier run.
3. Question : pourquoi les artefacts MLflow (modèles, figures) vont-ils dans un stockage objet et pas dans PostgreSQL ?
   Pourquoi SeaweedFS plutôt que MinIO en 2026 ?
