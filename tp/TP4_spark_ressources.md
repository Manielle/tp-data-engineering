# TP 4 : Spark piloté par Airflow & gestion des ressources (J2 après-midi)

Fichiers : `jobs/transform_orders.py`, `dags/shopflow_lib/spark_conf.py`,
`dags/lab_spark_profiles.py`, `dags/lab_spark_contention.py`.

Cluster de TP : **1 worker = 4 cœurs / 3 Go** (mode standard) ou **2 cœurs / 2 Go** (mode allégé).
Le driver tourne dans le conteneur `airflow` (mode *client*), les executors dans `spark-worker`.
Les profils s'adaptent à la taille du worker : `python -m shopflow_lib.spark_conf` les affiche.

## Planning de l'après-midi

| Heure | Activité |
|---|---|
| **13h30** | **Lancer `lab_spark_profiles`** (5 min) : il tourne en arrière-plan pendant le cours |
| 13h35 - 14h35 | Cours : chemin d'un job, ressources, mémoire, partitions, pathologies, contention |
| 14h35 - 15h05 | Partie A : anatomie d'un job |
| 15h05 - 15h55 | Partie B : analyser les 4 profils (History Server + Grafana) |
| 15h55 - 16h25 | Partie C : contention |
| 16h25 - 17h00 | Partie D : recommandation de profil + mise en commun |

> Durée de `lab_spark_profiles` mesurée par la recette (`smoke_test.py --full`) : ____ min
> (à renseigner par le formateur). S'il dépasse 60 min sur les postes : mode allégé.

## Au lancement (13h30)
1. Airflow → `lab_spark_profiles` → *Trigger*. Vérifiez que `profil_sous_dimensionne` passe en *running*.
2. Ouvrez http://localhost:8088 (Spark Master) : une application *RUNNING* doit apparaître.
3. Laissez tourner. Les 4 jobs écrivent leur journal d'événements : ils resteront consultables
   **après leur fin** dans le **Spark History Server** (http://localhost:18080).

## Partie A : anatomie d'un job (30 min)
1. Lisez `transform_orders.py`. Identifiez les **transformations** (paresseuses) et les **actions**
   (qui déclenchent un job). Combien de jobs Spark attendez-vous ?
2. History Server → application `shopflow-transform-equilibre` (la plus récente) :
   - *Jobs* : comptez les jobs et comparez avec votre estimation
   - *Stages* : repérez **Shuffle Read / Shuffle Write**. Quelles opérations les provoquent ?
   - *Executors* : nombre d'executors, cœurs, mémoire. Vérifiez `cores.max ÷ executor.cores`
   - *SQL / DataFrame* : trouvez un **BroadcastHashJoin**
3. Log Airflow de la tâche `profil_equilibre` : retrouvez la commande `spark-submit` générée.

## Partie B : analyser les 4 profils (50 min)
Pour chaque profil, relevez dans le History Server et Grafana (*Spark – Ressources du cluster*,
réglez la période sur la dernière heure) :

| Profil | Durée | Nb tâches (plus gros stage) | Durée médiane d'une tâche | Spill (mém./disque) | GC | Cœurs utilisés |
|---|---|---|---|---|---|---|
| sous_dimensionne | | | | | | |
| equilibre | | | | | | |
| trop_de_partitions | | | | | | |
| memoire_contrainte | | | | | | |

Questions :
1. Pourquoi `sous_dimensionne` est-il lent alors que la machine a de la ressource ?
2. `trop_de_partitions` : la durée d'une tâche est minuscule. Pourquoi le job reste-t-il lent ?
   Quelle règle de dimensionnement proposez-vous pour `spark.sql.shuffle.partitions` ?
3. `memoire_contrainte` : qu'est-ce que le **spill** ? Que montre la courbe de GC ? Le job a-t-il
   échoué (OOM) ? Expliquez le **modèle mémoire** d'un executor.
4. Tableau *ShopFlow – Pipeline, qualité & coûts* > *Cœurs-secondes par profil* : le profil le
   plus rapide est-il le moins coûteux ?

## Partie C : contention (30 min)
Déclenchez **`lab_spark_contention`** et observez **en direct** Spark Master (:8088), Airflow et Grafana :
1. Phase 1 : quel est l'état de `job_b` dans Spark ? Et dans Airflow ?
2. Phase 2 : comment le pool `spark_pool` change-t-il la situation ?
3. En production (YARN, Kubernetes, Databricks), quels mécanismes jouent le même rôle ?

## Partie D : recommandation (35 min)
Rédigez en binôme une recommandation de 10 lignes : quel profil pour la production de ShopFlow,
et pourquoi (performance, coût, robustesse) ? Mise en commun des choix.

## Bonus (si le binôme a terminé)
Déclenchez `shopflow_pipeline` avec *Trigger w/ config* :
- `no_broadcast = true` : quel type de jointure apparaît ? Comparez la tâche la plus longue à la
  médiane dans *Stages* : c'est le **data skew** (client C000042 = 15 % des commandes).
- `cache = true` : combien de fois `enriched` est-il réutilisé ? Gain observé ? Onglet *Storage* ?
- Activez AQE sur `trop_de_partitions` (`spark_conf.py`) et relancez ce seul profil.

## Livrable
Tableau rempli + recommandation argumentée (réutilisée dans le projet et la soutenance du jour 3).
