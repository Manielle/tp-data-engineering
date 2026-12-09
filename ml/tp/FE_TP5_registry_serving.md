# TP FE-5 : Registry, model card, serving et traces (J2, 13h30-14h15, démonstration guidée)

Notebook : `05_registry_serving.ipynb`

Chaîne : run documenté (fiche de features, model card, figures SHAP) → registry MLflow avec **porte de
qualité** (promotion seulement si l'AUC de test bat le champion) → alias `champion` → Feast
(materialize vers l'online store) → API FastAPI → métriques Prometheus → Grafana
→ **traces OpenTelemetry → Jaeger** (http://localhost:16686, service `churn-api`).

Démo de la panne simulée (formateur, 10 min) : relancer l'API avec `CHAOS_FEAST_LATENCY_MS=300`,
envoyer 30 requêtes, constater la hausse de latence dans Grafana, puis ouvrir une trace dans Jaeger :
le span `feast.get_online_features` occupe presque toute la durée. La métrique dit **combien**,
la trace dit **où**.

Questions à préparer pour la soutenance :
1. Pourquoi servir les features depuis Feast plutôt que les recalculer dans l'API ?
2. Que se passe-t-il quand un nouveau run est moins bon que le champion ?
3. Quels signaux de dérive surveille le tableau de bord ? Lesquels manquent ?
4. `mlflow models serve` : que gagne-t-on, que perd-on par rapport à l'API du kit ?
5. Métrique ou trace : laquelle consulter pour une alerte de latence, laquelle pour en trouver la cause ?
