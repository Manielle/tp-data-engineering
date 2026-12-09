# Requêtes PromQL : brief C (pilotage FinOps)

Toutes les requêtes se testent dans http://localhost:9090 (onglet *Query*) ou dans Grafana
(source de données *Prometheus*).

Rappels : un *counter* ne fait que monter, on l'exploite avec `rate()` / `increase()` ;
une *gauge* (jauge) se lit directement ; `sum by (label)` agrège en gardant un label.

**Unité de coût retenue : le cœur-seconde réservé** (cœurs demandés × durée du job). Sur un
cluster loué (Databricks, EMR, Kubernetes), on paie ce qui est **réservé**, pas ce qui est
réellement consommé : un cœur réservé mais inactif coûte autant qu'un cœur occupé.

## 1. Tâches Airflow en échec sur la dernière heure

```promql
sum by (dag_id, task_id) (increase(airflow_ti_finish{state="failed"}[1h]))
```
`airflow_ti_finish` est un compteur émis à chaque fin de tâche, avec l'état en label.
`increase(...[1h])` donne le nombre de fins en échec sur l'heure écoulée, par DAG et par tâche.
Résultat vide = aucun échec (la série n'existe qu'après le premier échec).
FinOps : un échec suivi de retries, c'est du calcul payé deux fois.

## 2. Fins de tâches par état et par minute pour notre DAG

```promql
sum by (state) (rate(airflow_ti_finish{dag_id="shopflow_pipeline"}[5m])) * 60
```
`rate()` donne un débit par seconde, lissé sur 5 min ; `* 60` le convertit en fins de tâche par
minute. `sum by (state)` sépare `success`, `failed`, `up_for_retry`…

## 3. Cœurs libres sur le worker Spark

```promql
max(metrics_worker_coresFree_Value)
```
Jauge exposée par le worker Spark (PrometheusServlet). 0 = cluster saturé : un nouveau job
partirait en *WAITING*. Des cœurs libres **pendant** un job signalent au contraire un job
sous-dimensionné : de la capacité payée mais inutilisée.

## 4. Nos métriques métier (poussées par `transform_orders.py` vers la Pushgateway)

Coût du dernier run, en cœurs-secondes, par profil :
```promql
max by (profile) (shopflow_spark_core_seconds{job="shopflow_spark"})
```

Efficacité : commandes traitées par cœur-seconde (plus c'est haut, mieux c'est) :
```promql
max by (profile) (shopflow_spark_rows_per_core_second{job="shopflow_spark"})
```

Mémoire réservée × durée (Go-secondes), l'autre composante du coût :
```promql
max by (profile) (shopflow_spark_memory_gb_seconds{job="shopflow_spark"})
```

Gain par rapport au profil de référence `sous_dimensionne` (objectif du brief : au moins 30 %) :
```promql
1 - (
  max(shopflow_spark_core_seconds{profile="equilibre"})
  /
  max(shopflow_spark_core_seconds{profile="sous_dimensionne"})
)
```
Ce sont des jauges : la Pushgateway garde la dernière valeur poussée pour chaque profil
(`grouping_key={"profile": ...}`), ce qui permet de comparer les profils côte à côte.

## 5. Âge des données (fraîcheur)

```promql
time() - max(shopflow_spark_last_success_timestamp_seconds{profile="equilibre"})
```
`time()` est l'heure courante ; on lui soustrait l'horodatage du dernier job Spark réussi du
pipeline de production : on obtient l'âge, en secondes, de la gold. Le pipeline est quotidien :
au-delà de 26 h (24 h + marge), les données sont en retard (alerte existante `ShopflowDataStale`).
FinOps : optimiser le coût ne doit jamais dégrader la fraîcheur, c'est le garde-fou.

## Bonus : requêtes d'entraînement

Mémoire heap par executor Spark (pendant un job) :
```promql
sum by (application_name, executor_id) (metrics_executor_JVMHeapMemory_bytes)
```

Part du temps passé en garbage collection (au-delà de 10 % : mémoire sous-dimensionnée) :
```promql
sum by (application_name, executor_id) (rate(metrics_executor_totalGCTime_seconds_total[1m]))
```

Contrôle qualité le plus dégradé (l'optimisation ne doit pas dégrader la qualité) :
```promql
bottomk(1, min by (dataset, check) (shopflow_quality_ratio_ok))
```
