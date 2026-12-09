# TP5 — Requêtes PromQL du brief C

## Chaîne de collecte

| Source | Qui pousse ou tire ? | Port et format | Exemple |
|---|---|---|---|
| Airflow | Airflow pousse vers StatsD Exporter. Prometheus tire les séries de l’exporter. | UDP DogStatsD sur 9125, puis HTTP texte Prometheus sur `statsd-exporter:9102/metrics`. | `airflow_ti_finish` |
| Spark Master et worker | Prometheus tire les métriques du servlet Spark. | HTTP Prometheus sur `spark-master:8080/metrics/master/prometheus` et `spark-worker:8081/metrics/prometheus` dans le réseau Docker. | Jauge des cœurs libres du worker |
| Executors Spark | Prometheus tire les métriques via le driver pendant le calcul. | HTTP Prometheus sur `airflow:4040/metrics/executors/prometheus`, ou 4041 si un second driver tourne. | Temps passé en GC par executor |
| Benchmark FinOps | La tâche Airflow pousse après validation de l’étoile. Prometheus tire depuis Pushgateway. | HTTP sur `pushgateway:9091`, puis lecture de `/metrics` au format Prometheus. | `shopflow_finops_cost_before_core_seconds` |

### 1. Échecs Airflow sur une heure

```promql
sum(increase(airflow_ti_failures[1h]))
```

`increase` estime la hausse du compteur sur une heure, en tenant compte des remises à zéro. Si aucune série d’échec n’a encore été créée, Prometheus peut afficher une valeur absente.

### 2. Fins de tâches par état et par minute

```promql
sum by (state) (rate(airflow_ti_finish{dag_id="shopflow_finops"}[5m])) * 60
```

`rate` donne un débit par seconde sur cinq minutes. On multiplie par 60 pour lire des fins de tâches par minute. La répartition par état aide à distinguer succès et échecs.

### 3. Cœurs libres du worker

```promql
max({__name__=~"metrics_.*worker_coresFree.*"})
```

C’est une jauge. Dans le lab à un worker, zéro signifie que tous ses cœurs sont attribués. Le motif sert à reconnaître le nom de métrique généré par Spark.

### 4. Nos deux mesures métier

```promql
shopflow_finops_cost_before_core_seconds{job="shopflow_finops"}
shopflow_finops_cost_after_core_seconds{job="shopflow_finops"}
```

Chacune représente `durée de traitement × plafond de cœurs` pour la dernière comparaison validée. Ce sont des jauges en cœurs-secondes. Le gain en pourcentage vaut `100 × (avant − après) / avant` et est aussi publié dans `shopflow_finops_reduction_percent`.

### 5. Âge des données mesurées

```promql
(time() - shopflow_last_push_timestamp_seconds{job="shopflow_finops"}) / 3600
```

Cette jauge affiche l’âge en heures de la dernière étoile de benchmark validée et publiée. Un échec conserve la dernière mesure valide dans Pushgateway. Pour la fraîcheur de ShopFlow en exploitation, suivre séparément le dernier `load_dwh` réussi.

## Alerte DSI

`ShopflowFinOpsGainInsuffisant` passe en alerte si un benchmark valide reste sous **30 % de réduction** pendant cinq minutes. Niveau `warning`. On traite la dérive en heures ouvrées, car cette règle signale un écart de coût et le pipeline peut continuer à livrer des données. Consulter [les règles Prometheus](http://localhost:9090/rules) ou [les alertes](http://localhost:9090/alerts). La règle est fournie dans [alerts-finops.yml](../../config/prometheus/alerts-finops.yml).

Le [point de contact Grafana de démonstration](../../config/grafana/provisioning/alerting/finops-contact.yml) utilise l’adresse fictive `dsi-finops@example.invalid`. La règle Prometheus indique le même destinataire dans son annotation. Le routage de notifications entre Prometheus et ce contact demanderait un Alertmanager configuré.
