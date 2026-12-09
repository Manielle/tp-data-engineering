# Requêtes PromQL (TP 5)

## 1. Tâches Airflow en échec sur la dernière heure

```promql
sum(increase(airflow_ti_failures[1h]))
```

`airflow_ti_failures` est un compteur : `increase` donne le nombre d'échecs ajoutés sur la dernière heure.

## 2. Fins de tâches par état et par minute pour le DAG

```promql
sum by (state) (rate(airflow_ti_finish{dag_id="shopflow_pipeline"}[5m])) * 60
```

`rate` donne les fins de tâches par seconde, multipliées par 60 pour les avoir par minute, et `sum by (state)` les sépare par état.

## 3. Cœurs libres sur le worker Spark

```promql
max({__name__=~"metrics_.*worker_coresFree.*"})
```

C'est une jauge, lue directement, avec un filtre sur `__name__` car le nom est généré par Spark.

## 4. Les deux métriques métier (brief C)

```promql
max by (variante) (shopflow_finops_core_seconds)
```

Coût du dernier run en cœurs-secondes (durée du job Spark × cœurs réservés), avant et après optimisation.

```promql
max by (variante) (shopflow_finops_core_seconds_per_million_rows)
```

Coût pour charger un million de lignes dans `fact_sales`, avant et après optimisation.

## 5. Âge des données (fraîcheur)

```promql
time() - max(shopflow_spark_last_success_timestamp_seconds)
```

Heure actuelle moins l'heure du dernier job Spark réussi : c'est l'âge des données en secondes.
