# TP 5 : Observabilité avec Prometheus & Grafana, intégrée au projet (J3)

Le jour 3, l'observabilité ne fait plus l'objet d'un TP séparé : elle se pratique **sur votre
projet**. Ce guide liste ce qui est attendu et sera vérifié en soutenance.

| Heure | Activité |
|---|---|
| 9h00 - 10h30 | Cours + démonstration en direct (chaîne de collecte, PromQL, Grafana, alertes) |
| 10h30 - 10h45 | Lancement du projet (briefs, attendus, format de soutenance) |
| 10h45 - 15h00 | Projet en binôme, dont ce parcours observabilité (~1 h conseillée) |
| 15h00 - 17h00 | Soutenances |

## Étape 1 : comprendre la chaîne de collecte (15 min, premier quart d'heure du projet)
Complétez : pour chaque source, **qui pousse / qui tire**, sur quel port, avec quel format.

| Source | Mécanisme | Point de collecte | Exemple de métrique |
|---|---|---|---|
| Airflow | DogStatsD (UDP, push) → statsd-exporter | `statsd-exporter:9102` | |
| Spark master/worker | PrometheusServlet (pull) | | |
| Executors Spark | endpoint du driver (pull, pendant le job) | | |
| Votre pipeline (métier) | Pushgateway (push) puis pull | | |

Repères : http://localhost:9102/metrics (Airflow), http://localhost:9091 (Pushgateway),
http://localhost:9090/targets (cibles).

## Étape 2 : instrumenter votre brief (20 min)
Poussez **au moins deux métriques métier** propres à votre brief avec
`shopflow_lib.metrics.push_metrics(...)`. Exemples :
- Brief A : nombre de clients exclus faute de consentement, nombre de lignes d'affinité
- Brief B : nombre d'anomalies détectées, horodatage de la dernière détection (fraîcheur 2 h)
- Brief C : cœurs-secondes avant / après optimisation

## Étape 3 : requêtes PromQL (15 min)
Écrivez dans `promql.md`, avec une phrase d'explication chacune :
1. tâches Airflow en échec sur la dernière heure ;
2. fins de tâches par état et par minute pour votre DAG ;
3. cœurs libres sur le worker Spark ;
4. vos deux métriques métier ;
5. l'âge de vos données (fraîcheur).

Rappels : *counter* → `rate()` / `increase()` ; *gauge* → valeur directe ; `sum by (label)` ;
`{__name__=~"..."}` pour les noms générés par Spark.

## Étape 4 : tableau de bord et alerte (20 min)
1. Dans Grafana, créez un tableau de bord **pour le destinataire de votre brief** (data scientist,
   équipe fraude ou DSI), 4 à 6 panneaux maximum : la donnée est-elle fraîche, complète, fiable ?
   Combien coûte-t-elle ?
2. Créez **une règle d'alerte** pertinente pour votre brief (ex. fraîcheur > SLA), avec un point de
   contact fictif. Préparez-vous à justifier : réveille-t-elle quelqu'un la nuit ? Pourquoi ?
3. Exportez le tableau de bord en JSON (*Share > Export*).

## Pour s'entraîner (facultatif, après la soutenance ou en autonomie)
Requêtes supplémentaires : mémoire par executor, part de GC, contrôle qualité le plus dégradé.
Déclencher volontairement `SparkAppsWaiting` (relancer `lab_spark_contention`) et
`AirflowTaskFailed` (arrêter `mock-api` pendant un run). Lire `scripts/build_dashboards.py`.

## Livrables (montrés en soutenance)
`promql.md` + JSON du tableau de bord + la règle d'alerte (capture ou export).
