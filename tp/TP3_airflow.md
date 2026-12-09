# TP 3 : Orchestrer le pipeline avec Airflow 3 (J2 matin, 10h15-12h30)

Compétence visée : **C1.9** (alimenter une base avec des données préparées, de façon fiable).
Fichier étudié : `dags/shopflow_pipeline.py`.

## Partie A : lire un DAG (25 min)
1. Ouvrez `shopflow_pipeline` dans l'UI (vue *Graph*). Retrouvez dans le code :
   - le **schedule**, `catchup`, `max_active_runs`
   - les **retries**, le backoff exponentiel et `execution_timeout`
   - les tâches TaskFlow (`@task`), le **sensor** et l'**opérateur** Spark
   - ce qui transite par **XCom**. Pourquoi des chemins et pas des DataFrames ?
2. Où sont définies la connexion `source_db` et la variable `api_client_secret` ?
   (indice : `docker-compose.yml`). Vérifiez dans *Admin > Connections / Variables*.

## Partie B : exécuter, casser, réparer (1 h)
1. Activez le DAG et déclenchez-le (*Trigger* → laissez le profil `equilibre`).
   Suivez l'exécution dans la vue *Grid*, ouvrez les **logs** de `extract_customers` :
   retrouvez les relances 429/500.
2. **Panne de source** : `docker compose stop mock-api`, puis relancez le DAG.
   Observez les retries, l'état *up_for_retry*, puis l'échec. Redémarrez l'API et faites un
   **Clear** de la tâche : seule la partie en échec est rejouée.
3. **Idempotence** : relancez deux fois le DAG pour la même date. Les tables de `dwh` sont-elles
   doublonnées ? Pourquoi ? (`docker compose exec postgres psql -U dwh -d dwh -c "\dt"`)
4. **Incrémental** : exécutez `SELECT shop_simulate_updates(20);` dans `shop`, relancez le DAG,
   consultez la variable `products_watermark`. Pourquoi n'est-elle mise à jour qu'*après* l'écriture silver ?
5. **Le modèle en étoile (pendant le run de l'étape 4).** La tâche `load_dwh` charge la gold en étoile :
   `fact_sales` (une ligne par commande) et quatre dimensions `dim_date`, `dim_customer`,
   `dim_product`, `dim_channel`. Ouvrez `sql/etoile.sql` et exécutez les requêtes 0 à 5 :
   `docker compose exec -T postgres psql -U dwh -d dwh < sql/etoile.sql`
   (PowerShell : `Get-Content sql/etoile.sql | docker compose exec -T postgres psql -U dwh -d dwh`)
   - Quel est le **grain** de `fact_sales` ? Que vérifie la requête 0 ?
   - Pourquoi `dim_customer` contient-elle un client `-1` (« INCONNU ») ?
   - Le prix est dans `fact_sales.unit_price` **et** dans `dim_product.current_unit_price` : pourquoi les deux ?
   - Écrivez la requête 6 (version flocon) et comptez les jointures.

## Partie C : gestion des ressources côté Airflow (50 min)
1. Dans `docker-compose.yml`, repérez `PARALLELISM`, `MAX_ACTIVE_TASKS_PER_DAG`, `MAX_ACTIVE_RUNS_PER_DAG`.
   Expliquez chacun.
2. *Admin > Pools* : à quoi sert `spark_pool` ? Quelle tâche l'utilise ?
3. Pourquoi le sensor est-il en `mode="reschedule"` ? Que se passerait-il en mode `poke`
   avec 10 DAG qui attendent un fichier ?
4. Ajoutez au DAG une tâche `notify_success` (PythonOperator ou `@task`) exécutée après
   `load_dwh`, qui affiche dans les logs le nombre de lignes chargées (XCom de `load_dwh`).

## Pour aller plus loin (lecture autonome)
Slides en annexe : choix de l'executor (Local, Celery, Kubernetes), secrets backends,
Airflow vs NiFi vs Dagster/Prefect.

## Livrable
DAG modifié (`notify_success`) + réponses aux questions.
