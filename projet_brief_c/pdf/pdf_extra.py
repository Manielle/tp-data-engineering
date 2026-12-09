# Sections TP3, TP4, TP5, brief C et questions de soutenance.
# Exécuté (exec) par build_pdf_complet.py : utilise ses helpers (H1, H2, H3, P, BL, CODE, BOX, TABLE...)
# et le dictionnaire M (mesures des profils, clé = nom du profil) + CONT (mesures contention).

def fmt(v, suffix=""):
    if v is None:
        return "—"
    if isinstance(v, float):
        v = f"{v:,.1f}".replace(",", " ").replace(".", ",")
    elif isinstance(v, int):
        v = f"{v:,}".replace(",", " ")
    return f"{v}{suffix}"


C = lambda s: f"<font face='Consolas'>{s}</font>"   # noqa: E731

# =================================================================================== TP3
story.append(PageBreak())
H1("4. TP 3 : Orchestrer le pipeline avec Airflow 3")
P("<b>Compétence visée :</b> C1.9 (alimenter une base avec des données préparées, de façon fiable). "
  f"<b>Fichier :</b> {C('dags/shopflow_pipeline.py')}.")
P("Objectif : comprendre comment Airflow enchaîne les étapes des TP1 et TP2 avec Spark et le "
  "chargement de l'entrepôt, et surtout comment il <b>résiste aux pannes</b> (retries, timeout), "
  "<b>partage les ressources</b> (pools) et garantit des <b>rejeux sans effet de bord</b> (idempotence).")

H2("4.1 Les concepts à comprendre")
TABLE(["Concept", "Définition", "Dans ShopFlow"], [
    ["DAG", "Graphe orienté sans cycle : les tâches et leurs dépendances", f"{C('shopflow_pipeline')}, 8 tâches"],
    ["Run", "Une exécution du DAG pour une date donnée", f"{C('scheduled__2026-12-09')}, {C('manual__...')}"],
    ["TaskFlow (@task)", "Une fonction Python devient une tâche ; sa valeur de retour part en XCom",
     "extract_*, quality_*, load_dwh, notify_success"],
    ["Opérateur", "Tâche prête à l'emploi pour un système externe", f"{C('SparkSubmitOperator')}"],
    ["Sensor", "Tâche qui attend une condition (fichier, table…)", f"{C('wait_for_orders')} : fichier {C('_SUCCESS')}"],
    ["XCom", "Petit message transmis d'une tâche à la suivante, stocké dans la base Airflow",
     "chemins de fichiers, watermark, comptages"],
    ["Retries", "Nombre de nouvelles tentatives automatiques en cas d'échec", "2, attente 20 s puis 40 s"],
    ["execution_timeout", "Durée maximale d'une tentative : au-delà, la tâche est tuée", "30 min (45 min pour Spark)"],
    ["Pool", "Nombre limité de « places » partagées entre tâches", f"{C('spark_pool')} : 1 place"],
    ["Idempotence", "Rejouer donne le même résultat qu'une seule exécution", "partitions écrasées, full refresh"],
], [3.2, 7.4, 6.4])

H2("4.2 La structure du DAG")
CODE('''
extract_customers (API) ──► quality_customers ──┐
extract_products  (PG)  ──► quality_products  ──┼──► spark_transform ──► load_dwh ──► notify_success
wait_for_orders (sensor) ───────────────────────┘
''', "shopflow_pipeline")
CODE('''
default_args = {
    "owner": "data-eng",
    "retries": 2,                               # 2 nouvelles tentatives après un échec
    "retry_delay": timedelta(seconds=20),       # première attente : 20 s
    "retry_exponential_backoff": True,          # 20 s, 40 s, 80 s...
    "max_retry_delay": timedelta(minutes=5),    # plafond
    "execution_timeout": timedelta(minutes=30), # une tentative ne dure jamais plus de 30 min
    "on_failure_callback": on_failure,          # compteur d'échecs -> Prometheus -> alerte
}

@dag(dag_id="shopflow_pipeline", schedule="@daily", start_date=datetime(2026, 11, 1),
     catchup=False,          # ne pas rejouer tous les jours manqués depuis le 1er novembre
     max_active_runs=1,      # un seul run à la fois : pas deux écritures concurrentes du silver
     default_args=default_args, ...)
''', "shopflow_pipeline.py · configuration")
BL([
    f"<b>{C('schedule=\"@daily\"')}</b> : un run par jour. <b>{C('catchup=False')}</b> : à l'activation, "
    "Airflow ne crée que le run de la dernière période, pas un run par jour depuis le 1er novembre.",
    f"<b>{C('max_active_runs=1')}</b> : observé en vrai, mon déclenchement manuel est resté en "
    f"<i>queued</i> tant que le run planifié n'était pas terminé.",
    f"<b>Deux niveaux de relance</b> : {C('get_with_retry')} relance <i>dans</i> la tâche (secondes, "
    "erreurs passagères), Airflow relance <i>la tâche entière</i> (dizaines de secondes, pannes plus longues).",
])

H2("4.3 Le code ajouté : notify_success")
CODE('''
@task
def notify_success(loaded: dict) -> None:
    """Résumé du chargement : `loaded` arrive par XCom (valeur de retour de load_dwh)."""
    total = sum(loaded.values())
    log.info("Pipeline ShopFlow du %s terminé : %s lignes chargées dans dwh (%s tables)",
             run_date(), f"{total:,}".replace(",", " "), len(loaded))
    for table, n in sorted(loaded.items()):
        log.info("  dwh.%-16s %10s lignes", table, f"{n:,}".replace(",", " "))

loaded = load_dwh()
[customers_silver, products_silver, orders_ready] >> spark_transform >> loaded
notify_success(loaded)      # passer l'XComArg crée aussi la dépendance load_dwh >> notify_success
''', "shopflow_pipeline.py · notify_success")
BL([
    f"{C('load_dwh')} renvoie un dictionnaire {C('{table: nb_lignes}')} : TaskFlow le stocke en XCom.",
    f"Passer {C('loaded')} en argument fait deux choses : Airflow récupère l'XCom au moment de "
    f"l'exécution, et crée la dépendance {C('load_dwh >> notify_success')} sans {C('>>')} explicite.",
    "Sortie réelle dans les logs de la tâche :",
])
CODE('''
Pipeline ShopFlow du 2026-12-09 terminé : 535 778 lignes chargées dans dwh (8 tables)
  dwh.channel_mix             450 lignes
  dwh.customer_value       20 000 lignes
  dwh.daily_revenue         1 890 lignes
  dwh.dim_channel               9 lignes
  dwh.dim_customer         20 001 lignes
  dwh.dim_date                 30 lignes
  dwh.dim_product             495 lignes
  dwh.fact_sales          492 903 lignes
''', "Log de notify_success (run du 09/12/2026)")

H2("4.4 Résultats et réponses")
H3("Partie A : lire le DAG")
BL([
    f"<b>Ce qui transite par XCom</b> : des chemins ({C('/opt/data/silver/customers.parquet')}), un JSON "
    f"{C('{path, new_watermark}')} et le dictionnaire des comptages. <b>Jamais de DataFrame</b> : les XCom "
    "sont stockés dans la base de métadonnées d'Airflow, faite pour de petites valeurs. 500 000 commandes "
    "la satureraient, et les tâches peuvent s'exécuter sur des workers différents : on partage un "
    "emplacement de stockage, pas la donnée.",
    f"<b>Connexion {C('source_db')} et variable {C('api_client_secret')}</b> : variables d'environnement "
    f"{C('AIRFLOW_CONN_SOURCE_DB')} et {C('AIRFLOW_VAR_API_CLIENT_SECRET')} dans {C('docker-compose.yml')}. "
    "Piège : elles <b>n'apparaissent pas</b> dans <i>Admin &gt; Connections / Variables</i>, car elles ne "
    f"sont pas stockées en base. Seule {C('products_watermark')}, créée par {C('Variable.set')}, y apparaît.",
])
H3("Partie B : exécuter, casser, réparer")
TABLE(["Étape", "Ce qui a été observé"], [
    ["Run planifié + run manuel", "Les deux runs sont verts en ≈ 3 min chacun (Spark ≈ 2 min, chargement ≈ 10 s)."],
    ["Idempotence", f"Après 2 runs pour la même date : {C('count(*) = count(DISTINCT order_id) = 492 903')} "
     "dans fact_sales. Aucun doublon."],
    ["Watermark", f"{C('products_watermark = 2026-12-08 10:59:35')}, la date des 20 produits modifiés par "
     f"{C('shop_simulate_updates(20)')}."],
    ["Requête 0 (grain)", "492 903 lignes pour 492 903 commandes : une ligne = une commande."],
    ["Requête 3 (client inconnu)", "0 % du CA sur le client -1 : toutes les commandes valides ont un client connu."],
    ["Requête 5 (cohérence)", "Total étoile = total de l'agrégat historique = 318 844 084,17."],
], [4.2, 12.8])
P("<b>Pourquoi aucune duplication ?</b> Chaque couche est réécrite et non complétée : la partition bronze "
  f"{C('dt=')} est écrasée, le silver aussi, et {C('load_dwh')} fait un DROP puis CREATE puis COPY "
  "<b>dans une seule transaction</b> (full refresh). Un lecteur voit l'ancienne table ou la nouvelle, "
  "jamais une table vide ou à moitié remplie.")
P(f"<b>Panne de source</b> ({C('docker compose stop mock-api')}), test rejoué le 09/12 :")
TABLE(["Heure", "extract_customers", "Ce qui se passe"], [
    ["12:15:01", "running", "1re tentative"],
    ["12:15:20", "up_for_retry", f"Échec : {C('NameResolutionError')} (le nom mock-api n'existe plus). Attente de 20 s."],
    ["≈ 12:15:40", "running → up_for_retry", "2e tentative, même erreur. Attente de 40 s (backoff exponentiel)."],
    ["12:16:38", "failed", f"3e tentative en échec. {C('quality_customers')}, {C('spark_transform')}, "
     f"{C('load_dwh')} et {C('notify_success')} passent en <i>upstream_failed</i>."],
], [2.4, 3.8, 10.8])
BL([
    f"Les branches produits ({C('extract_products')}, {C('quality_products')}) et commandes "
    f"({C('wait_for_orders')}) ont réussi quand même : une panne n'arrête que ce qui en dépend.",
    f"Après redémarrage de l'API, le <b>Clear</b> de {C('extract_customers')} avec <i>Downstream</i> a "
    "réinitialisé exactement les 5 tâches de la branche en échec. Les 3 tâches déjà vertes n'ont pas été "
    "rejouées.",
    f"<b>Constat</b> : l'échec se produit dans {C('get_token')}, appelé <b>avant</b> {C('get_with_retry')}. "
    "La demande de jeton n'est donc pas protégée par les relances internes : seuls les retries d'Airflow "
    "ont joué. Amélioration possible : passer aussi la demande de jeton par la logique de relance.",
])
P(f"<b>Watermark mis à jour après l'écriture silver</b> : {C('Variable.set')} est appelé à la fin de "
  f"{C('quality_products')}, après {C('save_parquet')}. Si l'écriture échoue, le watermark ne bouge pas et "
  "le run suivant relit les mêmes lignes. Si on l'avançait avant, les lignes de ce run seraient "
  "<b>perdues pour toujours</b>. Règle : on n'avance le curseur qu'après traitement réussi.")
H3("Le modèle en étoile")
BL([
    f"<b>Grain de fact_sales</b> : une ligne par commande ({C('order_id')} est une dimension dégénérée). "
    "La requête 0 vérifie qu'aucune commande n'est en double.",
    "<b>Client -1 « INCONNU »</b> : il reçoit les commandes dont le client est absent de dim_customer. "
    "Sans lui, la clé serait NULL et ces ventes disparaîtraient des jointures internes (CA sous-estimé).",
    f"<b>Prix à deux endroits</b> : {C('fact_sales.unit_price')} est le prix <b>au moment de la vente</b> "
    f"(historique, immuable) ; {C('dim_product.current_unit_price')} est le prix <b>actuel</b>, qui change. "
    "Le chiffre d'affaires se calcule toujours avec le prix historique.",
    "<b>Observation</b> : 70 000 commandes ont une tranche d'âge « inconnu » : c'est le client "
    f"« baleine » {C('C000042')} (15 % des commandes), dont la date de naissance a été invalidée au TP2.",
])
CODE('''
-- Requête 6 : version flocon de la requête 1 (category normalisée dans dim_category)
SELECT d.year, d.month, c.category,
       round(sum(f.amount)::numeric, 2) AS revenue, count(*) AS orders
FROM fact_sales f
JOIN dim_date     d USING (date_key)
JOIN dim_product  p USING (product_key)
JOIN dim_category c USING (category_key)        -- 3e jointure
WHERE f.status = 'paid'
GROUP BY d.year, d.month, c.category
ORDER BY d.year, d.month, revenue DESC;
''', "sql · requête 6")
P("Le flocon demande <b>3 jointures</b> au lieu de 2. L'étoile dénormalise la catégorie dans dim_product : "
  "un peu de redondance, mais des requêtes plus simples et plus rapides.")
H3("Partie C : les ressources")
TABLE(["Réglage", "Valeur", "Rôle"], [
    [C("PARALLELISM"), "8", "Maximum de tâches simultanées sur toute l'instance Airflow"],
    [C("MAX_ACTIVE_TASKS_PER_DAG"), "4", "Maximum de tâches simultanées pour un même DAG"],
    [C("MAX_ACTIVE_RUNS_PER_DAG"), "1", "Maximum de runs actifs par DAG (redéfini à 1 dans le DAG)"],
    [C("spark_pool"), "1 place", "Un seul job Spark à la fois : spark_transform, generate_orders, job_c/job_d"],
], [5.4, 2, 9.6])
P(f"<b>Sensor en {C('mode=\"reschedule\"')}</b> : entre deux vérifications (30 s), il <b>libère son slot</b>. "
  f"En mode {C('poke')}, il garde le slot en dormant : 10 DAG qui attendent un fichier occuperaient 10 slots "
  f"pendant une heure. Avec {C('PARALLELISM = 8')}, toute l'instance serait bloquée : plus aucune autre "
  "tâche ne démarre, y compris celle qui doit déposer le fichier. C'est un interblocage.")

# =================================================================================== TP4
story.append(PageBreak())
H1("5. TP 4 : Spark piloté par Airflow et gestion des ressources")
P(f"<b>Fichiers :</b> {C('jobs/transform_orders.py')}, {C('dags/shopflow_lib/spark_conf.py')}, "
  f"{C('dags/lab_spark_profiles.py')}, {C('dags/lab_spark_contention.py')}.")
P("Objectif : comprendre ce que coûte un job Spark, et pourquoi une configuration de ressources "
  "mal choisie le rend lent ou cher, même sur une machine qui a de la capacité.")
BOX("<b>Plateforme mesurée</b> : mode allégé, <b>1 worker = 2 cœurs / 2 Go</b>, environ 500 000 commandes. "
    "Le driver tourne dans le conteneur airflow (mode client), les executors dans spark-worker. "
    "Toutes les valeurs ci-dessous viennent de l'API du Spark History Server "
    f"({C('projet_brief_c/mesures_profils.py')}).")

H2("5.1 Les concepts à comprendre")
TABLE(["Concept", "Explication"], [
    ["Driver / executors", "Le driver planifie le travail ; les executors (JVM sur les workers) exécutent les tâches."],
    ["Transformation", f"Opération <b>paresseuse</b> ({C('filter')}, {C('join')}, {C('groupBy')}) : Spark note le plan sans rien calculer."],
    ["Action", f"Déclenche le calcul, donc un ou plusieurs <b>jobs</b> ({C('write')}, {C('count')}, {C('collect')})."],
    ["Job → stages → tâches", "Un job est découpé en stages aux frontières de shuffle ; un stage = une tâche par partition."],
    ["Shuffle", f"Redistribution des données entre executors par clé ({C('groupBy')}, {C('dropDuplicates')}, jointure non broadcast). Coûteux : disque + réseau."],
    ["Broadcast join", "La petite table est copiée sur chaque executor : la grosse table n'est pas redistribuée."],
    [C("spark.sql.shuffle.partitions"), "Nombre de partitions (donc de tâches) après un shuffle. 200 par défaut."],
    ["AQE", "Adaptive Query Execution : Spark ajuste le plan pendant l'exécution (fusion des petites partitions, skew)."],
    ["Spill", "Quand la mémoire d'exécution manque, Spark écrit des données intermédiaires sur disque."],
    ["GC", "Garbage collection de la JVM : temps passé à libérer la mémoire, perdu pour le calcul."],
], [4.2, 12.8])

H2("5.2 Les 4 profils comparés")
TABLE(["Profil", "Cœurs", "Mémoire / executor", "Shuffle partitions", "AQE"], [
    ["sous_dimensionne", "1 executor × 1 cœur", "768 Mo", "200", "non"],
    ["equilibre", "2 executors × 1 cœur", "768 Mo", "8 (4 × cœurs)", "oui"],
    ["trop_de_partitions", "2 executors × 1 cœur", "768 Mo", "2 000", "non"],
    ["memoire_contrainte", "1 executor × 2 cœurs", "512 Mo, fraction 0,3", "2", "non"],
], [4, 4, 3.6, 3.2, 2.2])

H2("5.3 Partie A : anatomie d'un job")
P(f"<b>Actions du job</b> (sans {C('--star')}) : 1 écriture silver, 3 écritures gold "
  f"({C('daily_revenue')}, {C('customer_value')}, {C('channel_mix')}) et 2 {C('count()')} de contrôle, "
  "soit <b>6 actions</b>. On pourrait attendre 6 jobs, mais Spark en lance <b>beaucoup plus</b> :")
BL([
    "chaque <b>broadcast</b> est collecté par un job dédié (produits, clients) ;",
    "avec AQE, chaque stage de shuffle devient un job séparé (Spark réoptimise entre deux stages) ;",
    f"la lecture des fichiers Parquet (schéma, liste des fichiers) peut lancer de petits jobs ;",
    f"les 2 {C('count()')} relisent tout depuis le bronze : <b>rien n'est mis en cache</b> par défaut, "
    f"{C('enriched')} est recalculé à chaque action.",
])
eq = M.get("lab-equilibre", {})
P(f"Mesuré sur le run de production (avec {C('--star')}, 5 écritures de plus) : <b>{fmt(M.get('shopflow-transform-equilibre', {}).get('jobs'))} jobs</b>. "
  f"Sur le lab {C('equilibre')} : <b>{fmt(eq.get('jobs'))} jobs</b>, "
  f"shuffle lu / écrit : {eq.get('shuffle_read', '—')} / {eq.get('shuffle_write', '—')}.")
BL([
    f"<b>Shuffles</b> : {C('dropDuplicates([\"order_id\"])')}, {C('repartition(\"order_date\")')} et chaque "
    f"{C('groupBy')} de la gold.",
    f"<b>BroadcastHashJoin</b> : visible dans l'onglet SQL, pour les jointures avec {C('products')} et "
    f"{C('customers')} (moins de 10 Mo chacune).",
    f"<b>Executors</b> : {C('cores.max ÷ executor.cores')} = 2 ÷ 1 = 2 executors pour equilibre ; 1 ÷ 1 = 1 pour "
    "sous_dimensionne ; 2 ÷ 2 = 1 pour memoire_contrainte.",
])

H2("5.4 Partie B : mesures des 4 profils")
rows = []
for name in ["sous_dimensionne", "equilibre", "trop_de_partitions", "memoire_contrainte"]:
    m = M.get(f"lab-{name}")
    if not m:
        rows.append([name, "non mesuré", "", "", "", "", "", ""])
        continue
    rows.append([name, fmt(m["duree_traitement_s"], " s"), fmt(m["taches_plus_gros_stage"]),
                 fmt(m["mediane_tache_ms"], " ms"), f"{m['spill_memoire']} / {m['spill_disque']}",
                 f"{fmt(m['gc_s'], ' s')} ({fmt(m['gc_pct_temps_taches'], ' %')})", fmt(m["coeurs"]),
                 fmt(m["coeurs_secondes"])])
TABLE(["Profil", "Durée de traitement", "Tâches (plus gros stage)", "Médiane d'une tâche",
       "Spill mém. / disque", "GC (part du temps)", "Cœurs", "Cœurs-secondes"],
      rows, [3.2, 1.9, 2, 1.8, 2.3, 2.3, 1.4, 2.1])
P("<i>Durée de traitement</i> = du premier job soumis à la fin du dernier, sans le démarrage de la JVM ni "
  f"l'attente {C('--hold-ui')}. <i>Cœurs-secondes</i> = cœurs réservés × durée : le coût (voir brief C).")
for line in ANALYSE_TP4:
    P(line)

H2("5.5 Partie C : contention")
for line in ANALYSE_CONT:
    if line == "TABLE_CONT":
        TABLE(["Heure (UTC)", "Cœurs utilisés", "Côté Spark", "Côté Airflow"], TABLE_CONT_ROWS,
              [3.4, 2.2, 6, 5.4])
    else:
        P(line)
P("<b>En production</b>, le même rôle est joué par : les <b>files YARN</b> (capacity / fair scheduler, quotas "
  "par équipe), les <b>ResourceQuota</b> et <b>LimitRange</b> de Kubernetes avec un ordonnanceur comme "
  "Volcano ou YuniKorn (gang scheduling : on ne démarre un job que si toutes ses ressources sont "
  "disponibles), les <b>cluster policies</b> et l'autoscaling de Databricks, et côté orchestrateur, les "
  "pools Airflow.")

H2("5.6 Partie D : recommandation de profil pour la production")
for line in RECO_TP4:
    P(line)

# =================================================================================== TP5
story.append(PageBreak())
H1("6. TP 5 : Observabilité avec Prometheus et Grafana")
P("Objectif : savoir, sans ouvrir les logs, si le pipeline tourne, si ses données sont fraîches, "
  "complètes et fiables, et combien il coûte. Le TP5 se pratique sur le brief du projet : ici le "
  "<b>brief C (FinOps)</b>.")

H2("6.1 Les concepts à comprendre")
TABLE(["Concept", "Explication"], [
    ["Pull (scrape)", "Prometheus vient <b>lire</b> chaque cible toutes les 5 s (endpoint /metrics)."],
    ["Push", "Un job batch peut finir avant d'être lu : il <b>pousse</b> ses métriques vers la Pushgateway, "
     "que Prometheus lit ensuite."],
    ["Counter", "Ne fait qu'augmenter (nombre de tâches terminées). On l'exploite avec rate() / increase()."],
    ["Gauge (jauge)", "Monte et descend (cœurs libres, durée du dernier job). On la lit directement."],
    ["Label", "Dimension d'une série (dag_id, state, profile). Chaque combinaison = une série distincte."],
    ["Cardinalité", "Nombre de séries. Un label à valeurs illimitées (order_id, customer_id) fait exploser Prometheus."],
    ["Alerte", "Expression PromQL évaluée en continu ; <i>for: 5m</i> = vraie pendant 5 min avant de notifier."],
], [3.4, 13.6])

H2("6.2 Étape 1 : la chaîne de collecte")
TABLE(["Source", "Mécanisme", "Point de collecte", "Exemple de métrique"], [
    ["Airflow", "DogStatsD (UDP, push) → statsd-exporter, qui convertit les tags en labels",
     C("statsd-exporter:9102"), C("airflow_ti_finish{dag_id, task_id, state}")],
    ["Spark master / worker", "PrometheusServlet (pull)",
     f"{C('spark-master:8080/metrics/master/prometheus')}<br/>{C('spark-worker:8081/metrics/prometheus')}",
     C("metrics_worker_coresFree_Value")],
    ["Executors Spark", "Endpoint du driver (pull), <b>seulement pendant le job</b>",
     C("airflow:4040/metrics/executors/prometheus"), C("metrics_executor_totalGCTime_seconds_total")],
    ["Notre pipeline (métier)", f"{C('push_metrics()')} → Pushgateway (push), puis Prometheus (pull)",
     C("pushgateway:9091"), C("shopflow_spark_core_seconds{profile}")],
], [3, 4.6, 4.9, 4.5])
P(f"Pourquoi les cibles {C('spark-driver')} sont-elles <i>DOWN</i> la plupart du temps ? Le driver n'existe "
  "que pendant un job : entre deux jobs, il n'y a rien à lire. C'est normal, et c'est la raison d'être de la "
  f"Pushgateway pour les jobs batch. Dans {C('prometheus.yml')}, {C('honor_labels: true')} garde les labels "
  f"poussés ({C('job')}, {C('profile')}) au lieu de les remplacer par ceux de la Pushgateway.")

H2("6.3 Étape 2 : instrumenter le brief C")
P(f"Trois métriques métier ajoutées à la fin de {C('jobs/transform_orders.py')} et poussées avec "
  f"{C('grouping_key={\"profile\": ...}')} (une série par profil) :")
CODE('''
cores_max = int(sconf.get("spark.cores.max", "0"))
executor_cores = int(sconf.get("spark.executor.cores", "1"))
executor_mem_mb = mb(sconf.get("spark.executor.memory", "1g"))
n_executors = max(1, cores_max // max(1, executor_cores))
core_seconds = cores_max * duration                                  # cœurs × secondes
memory_gb_seconds = n_executors * executor_mem_mb / 1024 * duration  # Go × secondes

push(a.profile, {
    "core_seconds": core_seconds,
    "memory_gb_seconds": memory_gb_seconds,
    "rows_per_core_second": rows_valid / core_seconds if core_seconds else 0,
    "executors": n_executors,
    ...                                                              # métriques existantes
})
''', "transform_orders.py · métriques FinOps")
BL([
    f"<b>{C('core_seconds')}</b> : on paie les cœurs <b>réservés</b>, qu'ils travaillent ou non. "
    "C'est l'unité de facturation de Databricks, EMR ou Kubernetes.",
    f"<b>{C('memory_gb_seconds')}</b> : l'autre composante du coût (mémoire réservée × durée).",
    f"<b>{C('rows_per_core_second')}</b> : l'efficacité, comparable entre profils et entre jours "
    "même si le volume change.",
    f"La fonction {C('push()')} est protégée par un {C('try/except')} : <b>la supervision ne doit jamais "
    "faire échouer le pipeline</b>.",
])

H2("6.4 Étape 3 : requêtes PromQL")
P(f"Le fichier complet est {C('projet_brief_c/promql.md')}. L'essentiel :")
TABLE(["Besoin", "Requête", "Explication"], [
    ["Tâches en échec (1 h)", C('sum by (dag_id, task_id) (increase(airflow_ti_finish{state="failed"}[1h]))'),
     "Counter → increase() sur 1 h"],
    ["Fins de tâches / minute", C('sum by (state) (rate(airflow_ti_finish{dag_id="shopflow_pipeline"}[5m])) * 60'),
     "rate() = par seconde, × 60"],
    ["Cœurs libres", C("max(metrics_worker_coresFree_Value)"), "Gauge : valeur directe"],
    ["Coût par profil", C("max by (profile) (shopflow_spark_core_seconds)"), "Métrique métier n° 1"],
    ["Efficacité", C("max by (profile) (shopflow_spark_rows_per_core_second)"), "Métrique métier n° 2"],
    ["Gain vs référence", C('1 - max(shopflow_spark_core_seconds{profile="equilibre"}) / max(shopflow_spark_core_seconds{profile="sous_dimensionne"})'),
     "Objectif ≥ 30 %"],
    ["Âge de la gold", C('time() - max(shopflow_spark_last_success_timestamp_seconds{profile="equilibre"})'),
     "Fraîcheur, en secondes"],
], [3, 9.6, 4.4])

H2("6.5 Étape 4 : tableau de bord et alerte")
P(f"Tableau de bord <b>« ShopFlow – FinOps (brief C) »</b>, destiné à la DSI, créé par "
  f"{C('projet_brief_c/build_dashboard_finops.py')} et exporté dans {C('dashboard_finops.json')}. "
  "Six panneaux, quatre questions :")
TABLE(["Panneau", "Question à laquelle il répond", "Seuils"], [
    ["Coût du run de production", "Combien coûte le pipeline chaque jour ?", "vert &lt; 250, orange &lt; 400, rouge"],
    ["Gain vs référence", "L'objectif de −30 % est-il tenu ?", "rouge &lt; 20 %, orange &lt; 30 %, vert"],
    ["Âge de la gold", "La donnée est-elle fraîche ? (garde-fou)", "orange &gt; 24 h, rouge &gt; 26 h"],
    ["Contrôle qualité le plus dégradé", "La qualité est-elle préservée ? (garde-fou)", "rouge &lt; 95 %, vert ≥ 98 %"],
    ["Coût par profil", "Quelle configuration coûte le moins ?", "barres"],
    ["Efficacité par profil", "Quelle configuration traite le plus par cœur-seconde ?", "barres"],
], [4.4, 8, 4.6])
P(f"<b>Alerte</b> « ShopFlow : coût du pipeline au-dessus du budget » ({C('build_alert_finops.py')}, "
  f"export {C('alerte_finops.yaml')}) : {C('max(shopflow_spark_core_seconds{profile=\"equilibre\"}) &gt; 250')}, "
  f"vraie pendant 5 min, gravité <b>warning</b>, envoyée par email au point de contact fictif "
  f"« DSI FinOps ». Budget de 250 cœurs-secondes ≈ coût mesuré du run de production + 40 % de marge.")
TABLE(["Gravité (convention du cours)", "Action"], [
    ["critical", "Astreinte, de jour comme de nuit"],
    ["<b>warning</b> (notre alerte)", "Ticket, traité en heures ouvrées"],
    ["info", "Rapport hebdomadaire"],
], [6, 11])
BOX("<b>Réveille-t-elle quelqu'un la nuit ? Non.</b> Un dépassement de budget n'est pas une panne : les "
    "données sont produites, simplement plus cher. Le coût d'un run de trop est faible, la DSI peut le "
    "traiter le lendemain en heures ouvrées. Réveiller quelqu'un doit être réservé à ce qui menace le "
    "métier tout de suite (pipeline en échec, données périmées) : sinon on crée de la <b>fatigue "
    "d'alerte</b>, et les vraies alertes finissent ignorées.")

# =================================================================================== BRIEF C
story.append(PageBreak())
H1("7. Le projet : brief C, pilotage FinOps")
P("<b>Demande de la DSI :</b> réduire le coût du pipeline de 30 %. Mesurer le coût actuel (cœurs × secondes), "
  "proposer et démontrer une configuration optimisée (ressources Spark, partitions, cache, fréquence), "
  "<b>sans dégrader la qualité</b>.")
H2("7.1 Démarche")
BL([
    "<b>Mesurer avant d'optimiser</b> : le même job, les mêmes données, quatre configurations (TP4). "
    "Une mesure par l'API du History Server, une autre par les métriques poussées à chaque run.",
    "<b>Une unité de coût unique</b> : le cœur-seconde réservé. Simple, additive, proche de la facturation réelle.",
    "<b>Une référence</b> : le profil <i>sous_dimensionne</i>, configuration « par défaut » "
    "(1 cœur, 200 partitions, sans AQE).",
    "<b>Des garde-fous</b> : la fraîcheur (âge de la gold) et la qualité (ratio des contrôles) ne doivent pas "
    "se dégrader ; ils sont sur le même tableau de bord que le coût.",
    "<b>Surveiller dans la durée</b> : métrique à chaque run, tableau de bord et alerte de budget.",
])
H2("7.2 Résultats")
for line in RESULTATS_BRIEF:
    P(line)
H2("7.3 Leviers et limites")
TABLE(["Levier", "Effet attendu", "Statut"], [
    ["Ajuster cœurs et partitions", "Moins de tâches inutiles, cœurs réellement occupés", "Mesuré (TP4)"],
    ["AQE (adaptive query execution)", "Fusion automatique des petites partitions, gestion du skew", "Activé dans equilibre"],
    [f"Cache de {C('enriched')}", "Évite de recalculer la jointure pour chaque écriture", "À mesurer (option --cache)"],
    ["Supprimer les count() de contrôle", "Deux relectures complètes en moins", "Piste (garder les comptages via les métriques Spark)"],
    ["Incrémental par partition", "Ne traiter que les nouveaux jours au lieu des 30", "Piste production"],
    ["Fréquence", "Le CA est quotidien : inutile de tourner plus souvent", "Conservé à @daily"],
], [4.6, 7.6, 4.8])
BL([
    "<b>Limites de la mesure</b> : un seul run par profil, sur une machine partagée avec d'autres "
    "conteneurs : il faudrait la médiane de plusieurs runs. Le cœur-seconde ignore la mémoire, le "
    "stockage et le réseau.",
    "<b>Le cœur réservé n'est pas le cœur utilisé</b> : un profil peut réserver 2 cœurs et n'en occuper "
    "qu'un. Le panneau « cœurs libres pendant le job » le montre.",
])

# =================================================================================== QUESTIONS
story.append(PageBreak())
H1("8. Questions possibles en soutenance")
P("Chaque étudiant répond seul à une question sur une partie qu'il n'a pas présentée. La grille note "
  "l'exactitude (4 pts), la justification d'un choix (2 pts) et le recul : limites, passage à l'échelle, "
  "alternative en production (2 pts). Les réponses ci-dessous sont des éléments attendus, à dire avec "
  "vos mots.")


def QA(q, a):
    t = Table([[Paragraph(f"<b>Q.</b> {q}", ParagraphStyle("q", parent=S["body"], fontName="Arial-Bold",
                                                                textColor=ACCENT, spaceAfter=0))],
               [Paragraph(a, S["note"])]], colWidths=[17 * cm])
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), NOTE_BG), ("BOX", (0, 0), (-1, -1), 0.5, CODE_BORDER),
        ("LEFTPADDING", (0, 0), (-1, -1), 8), ("RIGHTPADDING", (0, 0), (-1, -1), 8),
        ("TOPPADDING", (0, 0), (-1, -1), 4), ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
    ]))
    group = [t, Spacer(1, 5)]
    while story and isinstance(story[-1], Paragraph) and story[-1].style.name in ("h1", "h2", "h3"):
        group.insert(0, story.pop())
    story.append(KeepTogether(group))


H2("8.1 Orchestrer : timeout, pools, idempotence et retries")
QA("Quelle différence entre retries et execution_timeout ?",
   "<b>retries</b> = combien de fois Airflow relance une tâche qui a échoué. <b>execution_timeout</b> = durée "
   "maximale d'<i>une</i> tentative : au-delà, Airflow la tue et la compte comme un échec (qui peut alors "
   "être relancé). Le timeout protège d'une tâche bloquée (API qui ne répond plus, job Spark en attente de "
   "ressources) qui occuperait un slot indéfiniment. Ici 30 min, 45 min pour Spark.")
QA("Pourquoi un timeout dans requests.get en plus de execution_timeout ?",
   "Ils n'agissent pas au même niveau. Le timeout HTTP (30 s) coupe <b>un appel</b> qui ne répond pas, et "
   f"{C('get_with_retry')} peut alors réessayer. execution_timeout coupe <b>toute la tâche</b>. Sans timeout HTTP, "
   "un seul appel bloqué consommerait tout le budget de 30 min.")
QA("Pourquoi un backoff exponentiel plutôt qu'un délai fixe ?",
   "Une panne qui dure demande des attentes de plus en plus longues : on laisse au service le temps de "
   "récupérer sans le bombarder. Le <b>jitter</b> (part aléatoire) évite que tous les clients réessaient au "
   "même instant (<i>thundering herd</i>). Le plafond (30 s dans le code, 5 min dans Airflow) borne l'attente.")
QA("Toutes les erreurs doivent-elles être relancées ?",
   "Non. Les erreurs <b>transitoires</b> (429, 5xx, réseau) oui. Les erreurs <b>définitives</b> (400, 403, 404, "
   f"données invalides) non : réessayer donne le même résultat. D'où {C('AirflowFailException')} dans "
   f"{C('quality_customers')} : une source cassée échoue tout de suite, sans retry.")
QA("À quoi sert un pool ? Quelle différence avec parallelism ?",
   f"Un pool est un nombre de places partagé entre des tâches <b>choisies</b>, quel que soit leur DAG. "
   f"{C('spark_pool')} (1 place) garantit qu'un seul job Spark tourne à la fois sur un cluster trop petit "
   f"pour deux. {C('parallelism')} limite toutes les tâches de l'instance, sans distinction : il ne protège "
   "pas une ressource précise.")
QA("Que se passe-t-il sans le pool quand deux jobs Spark partent en même temps ?",
   "Le premier prend tous les cœurs, le second reste en <i>WAITING</i> côté Spark mais apparaît "
   "<i>running</i> dans Airflow : il consomme un slot, son timeout tourne, et il peut échouer sans avoir "
   "rien calculé. Avec le pool, le second attend <i>dans Airflow</i> (état <i>queued</i>), sans rien "
   "réserver côté Spark.")
QA("Comment avez-vous rendu le pipeline idempotent ?",
   "À chaque couche, on <b>remplace</b> au lieu d'ajouter : partition bronze datée écrasée (avec écriture "
   f"{C('.tmp')} puis renommage atomique), silver écrasé, {C('partitionOverwriteMode=dynamic')} côté Spark, "
   "et full refresh de l'entrepôt dans une transaction. Preuve : deux runs pour la même date donnent "
   "492 903 lignes et 492 903 order_id distincts.")
QA("Le full refresh passe-t-il à l'échelle ? Quelle alternative ?",
   "Non : recharger toute la table chaque jour devient coûteux. Alternative : chargement incrémental par "
   f"partition (remplacer seulement les jours touchés), ou {C('MERGE')} / {C('INSERT ... ON CONFLICT')} "
   "sur une clé, qui reste idempotent.")
QA("Pourquoi le watermark n'est-il mis à jour qu'après l'écriture silver ?",
   "Pour ne jamais perdre de données. Si l'écriture échoue après avoir avancé le watermark, le run suivant "
   "ne relirait pas ces lignes. On avance le curseur seulement quand le traitement est confirmé "
   "(sémantique <i>at-least-once</i>, rendue sûre par le dédoublonnage de merge_products).")
QA("Pourquoi passer des chemins par XCom et pas des DataFrames ?",
   "Les XCom sont stockés dans la base de métadonnées d'Airflow, faite pour de petites valeurs. Des données "
   "volumineuses la satureraient, et les tâches peuvent s'exécuter sur des machines différentes.")
QA("Pourquoi le sensor est-il en mode reschedule ?",
   "En mode poke, il occupe un slot en dormant. Plusieurs sensors en attente peuvent bloquer toute "
   "l'instance (interblocage). En reschedule, il libère son slot entre deux vérifications.")
QA("catchup=False : pourquoi ? Et si on voulait recharger le mois dernier ?",
   "Sans cela, l'activation du DAG créerait un run par jour depuis start_date. Pour un rechargement "
   f"volontaire, on lance un <b>backfill</b> ({C('airflow backfill create')}) sur la période voulue. "
   "C'est sûr uniquement parce que le pipeline est idempotent.")
QA("max_active_runs=1 : quel problème évite-t-il ?",
   "Deux runs simultanés écriraient le même silver et la même gold en même temps : résultat incohérent. "
   "Avec 1, les runs s'enchaînent (observé : le run manuel est resté en <i>queued</i>).")

H2("8.2 Observer : PromQL, Pushgateway, tableaux de bord, alertes")
QA("Pourquoi une Pushgateway ? Prometheus ne lit-il pas tout seul ?",
   "Prometheus fonctionne en <b>pull</b> : il vient lire des endpoints toutes les 5 s. Un job batch (Spark, "
   "tâche Airflow) peut se terminer entre deux lectures, et ses métriques disparaîtraient avec lui. Il les "
   "<b>pousse</b> donc vers la Pushgateway, qui les garde et que Prometheus lit ensuite.")
QA("Quel est le piège de la Pushgateway ?",
   "Elle garde la <b>dernière valeur poussée indéfiniment</b>. Si le job ne tourne plus, la métrique "
   "reste affichée comme si tout allait bien. D'où la métrique d'horodatage "
   f"({C('last_success_timestamp_seconds')}) et l'alerte de fraîcheur sur {C('time() - ...')}.")
QA("Counter ou gauge : comment choisir, et quelle fonction PromQL ?",
   f"Un <b>counter</b> ne fait que monter (tâches terminées, échecs) : on lit son évolution avec {C('rate()')} "
   f"(débit par seconde) ou {C('increase()')} (augmentation sur une fenêtre). Une <b>gauge</b> monte et descend "
   "(cœurs libres, coût du dernier run) : on la lit directement. rate() sur une gauge n'a pas de sens.")
QA("Différence entre rate() et increase() ?",
   f"{C('rate(x[5m])')} = augmentation moyenne <b>par seconde</b> sur 5 min. {C('increase(x[1h])')} = "
   "augmentation <b>totale</b> sur 1 h (≈ rate × 3 600). Les deux gèrent les remises à zéro du compteur "
   "(redémarrage du processus).")
QA("Pourquoi ne pas mettre customer_id en label ?",
   "Chaque combinaison de labels crée une série. 20 000 clients = 20 000 séries par métrique : c'est "
   "l'explosion de <b>cardinalité</b>, qui sature la mémoire de Prometheus. Les labels doivent avoir peu "
   "de valeurs possibles (dag_id, state, profile). Le détail par client va dans l'entrepôt, pas dans "
   "Prometheus.")
QA("Comment avez-vous conçu le tableau de bord ?",
   "Pour son destinataire (la DSI), 6 panneaux qui répondent à 4 questions : combien ça coûte, l'objectif "
   "est-il tenu, la donnée est-elle fraîche, la qualité est-elle préservée. Les chiffres clés en haut "
   "(stat avec seuils couleur), le détail dessous. Pas de métriques techniques que la DSI ne saurait pas "
   "interpréter.")
QA("Quelle alerte avez-vous créée, et réveille-t-elle quelqu'un la nuit ?",
   "Coût du run de production supérieur à 250 cœurs-secondes pendant 5 min, gravité warning (ticket en "
   "heures ouvrées, selon la convention critical / warning / info), email à la DSI. "
   "<b>Non</b>, elle ne réveille personne : un dépassement de budget n'empêche pas le métier de "
   "travailler. Réveiller quelqu'un est réservé aux pannes qui ont un impact immédiat, sinon on crée de "
   "la fatigue d'alerte.")
QA("À quoi sert la clause for: dans une alerte ?",
   "L'expression doit rester vraie pendant cette durée avant de notifier. Cela évite d'alerter sur un "
   "pic passager (un scrape raté, une valeur transitoire). Contrepartie : l'alerte arrive plus tard.")
QA("Pourquoi les cibles spark-driver sont-elles DOWN ?",
   "Le driver n'existe que pendant un job. Entre deux jobs, il n'y a rien à lire : c'est normal. L'alerte "
   f"{C('TargetDown')} les exclut d'ailleurs explicitement.")
QA("Comment Airflow envoie-t-il ses métriques ?",
   "En <b>StatsD</b> (UDP, push, format DogStatsD avec tags) vers statsd-exporter, qui les convertit en "
   "métriques Prometheus et transforme les tags en labels. Prometheus lit ensuite statsd-exporter (pull). "
   "L'UDP n'attend pas de réponse : si l'exporteur est en panne, Airflow n'est pas ralenti.")
QA("Comment mesurer la fraîcheur des données ?",
   f"{C('time() - max(shopflow_spark_last_success_timestamp_seconds)')} : l'âge du dernier succès, en "
   "secondes. On le compare au SLA (26 h pour un pipeline quotidien, avec marge). C'est plus fiable que "
   "« le DAG est vert » : un DAG peut être vert sans avoir rien chargé.")

H2("8.3 Spark et FinOps")
QA("Pourquoi sous_dimensionne est-il lent alors que la machine a de la capacité ?",
   "Il ne <b>réserve</b> qu'un cœur (cores.max = 1) : un seul executor traite les tâches une par une, "
   "même si le worker en a d'autres libres. En plus, 200 partitions de shuffle sans AQE pour ce petit "
   "volume créent des centaines de tâches minuscules, chacune avec son coût fixe d'ordonnancement.")
QA("trop_de_partitions : les tâches sont rapides, pourquoi le job est-il lent ?",
   "2 000 partitions = 2 000 tâches par shuffle sur 2 cœurs. Chaque tâche a un coût fixe (planification, "
   "sérialisation, ouverture de fichiers de shuffle) qui dépasse son travail utile. Règle : viser des "
   "partitions de 100 à 200 Mo, et 2 à 4 fois le nombre de cœurs ; ou activer AQE qui fusionne les "
   "petites partitions.")
QA("Qu'est-ce que le spill ? Qu'est-ce que le modèle mémoire d'un executor ?",
   "Le heap d'un executor (moins 300 Mo réservés) est partagé : <i>spark.memory.fraction</i> (0,6 par "
   "défaut) pour l'exécution et le stockage (cache), le reste pour les objets utilisateur. Quand la mémoire "
   "d'exécution manque (tri, agrégation, jointure), Spark écrit sur disque : c'est le <b>spill</b>. Il "
   "ralentit sans faire échouer. Sous pression, la JVM passe aussi plus de temps en GC.")
QA("Le profil le plus rapide est-il le moins coûteux ?",
   "Pas forcément : coût = cœurs réservés × durée. Doubler les cœurs pour gagner 10 % de temps augmente le "
   "coût. Il faut comparer les cœurs-secondes, pas la durée seule.")
QA("Qu'est-ce que le data skew, et comment le voir ?",
   "Une clé surreprésentée (C000042 = 15 % des commandes) se retrouve dans une seule partition après un "
   "shuffle : une tâche « traînarde » beaucoup plus longue que la médiane. On le voit dans <i>Stages</i> "
   "(max ≫ médiane). Remèdes : broadcast join, AQE skew join, salage de la clé.")
QA("Pourquoi un broadcast join ici ?",
   "Les tables produits (500 lignes) et clients (20 000) sont petites : on les copie sur chaque executor, "
   "et les 500 000 commandes ne sont pas redistribuées. Sans broadcast, Spark fait un sort-merge join "
   "avec shuffle des deux côtés.")

H2("8.4 Concepts du cours")
QA("ETL ou ELT : qu'est-ce que ShopFlow fait ?",
   "Les deux. ETL pour la partie sensible : la pseudonymisation a lieu avant d'écrire le silver, donc aucune "
   "donnée personnelle directe n'est stockée au-delà du bronze. Puis Spark calcule la gold, chargée dans "
   "l'entrepôt. En ELT pur, on chargerait le brut dans l'entrepôt et on transformerait en SQL (dbt).")
QA("Lambda ou Kappa : lequel pour ShopFlow ?",
   "Ni l'un ni l'autre : le besoin est quotidien, un batch suffit. Avant de choisir une architecture temps "
   "réel, il faut vérifier que la fraîcheur exigée justifie un traitement continu 24 h/24 (et son coût : "
   "brokers et moteurs allumés en permanence).")
QA("Qu'est-ce qu'une SCD, et laquelle est utilisée ici ?",
   "Une dimension à évolution lente. dim_product.current_unit_price est de type 1 (on écrase avec la valeur "
   "courante). Le prix de vente historique est conservé dans le fait, donc le CA passé ne bouge pas. Pour "
   "garder l'historique d'un attribut de client (pays), il faudrait un type 2 : une ligne par version, avec "
   "valid_from et valid_to.")
QA("Pourquoi Parquet plutôt que CSV pour le silver et la gold ?",
   "Colonnaire et compressé : 5 à 10 fois plus petit, on ne lit que les colonnes utiles, et les statistiques "
   "min/max par bloc permettent de sauter des blocs entiers. Le schéma est stocké avec les données.")
QA("Incrémental par watermark ou CDC ?",
   "Le watermark est simple mais rate les suppressions et dépend d'un updated_at fiable. Le CDC lit le "
   "journal de la base (WAL) : il capte tout, y compris les DELETE, en quasi temps réel, mais demande de "
   "l'outillage (Debezium, Kafka) et des droits DBA.")
QA("Quel executor Airflow choisir en production ?",
   "LocalExecutor suffit pour un kit ou une petite équipe. Celery pour une charge régulière avec des workers "
   "permanents. Kubernetes pour des charges hétérogènes (un pod par tâche, ressources isolées). Un service "
   "managé si personne ne peut opérer la plateforme. Dans tous les cas, Airflow orchestre et ne calcule pas.")
QA("Qu'apporte un opérateur différable par rapport à un sensor en reschedule ?",
   "Le sensor en reschedule libère son slot entre deux vérifications, mais repasse par le scheduler à chaque "
   "fois. Un opérateur différable confie l'attente au triggerer (asyncio) : des milliers d'attentes tiennent "
   "dans un seul processus, pour quelques Mo, sans aucun slot occupé.")
QA("Comment calculer le nombre d'executors et vérifier qu'un profil peut démarrer ?",
   "executors = cores.max ÷ executor.cores. Il faut que executors × (executor.memory + overhead, au moins "
   "384 Mo) tienne dans la mémoire du worker, et que cores.max ne dépasse pas les cœurs disponibles ; sinon "
   "l'application reste en WAITING.")
QA("Où vont les 1 Go d'un executor ?",
   "300 Mo réservés ; (1 024 − 300) × 0,6 ≈ 434 Mo de mémoire unifiée, partagée entre exécution et stockage ; "
   "le reste (≈ 290 Mo) pour les objets utilisateur ; plus 384 Mo d'overhead hors heap. Le conteneur fait "
   "donc environ 1,4 Go.")
QA("SLI, SLO, SLA : quelle différence ? Donnez-les pour votre brief.",
   "SLI = ce qu'on mesure ; SLO = l'objectif interne ; SLA = l'engagement contractuel. Brief C : SLI = "
   "cœurs-secondes par run de production ; SLO = coût ≤ 70 % de la référence sur 30 jours, avec une gold "
   "fraîche de moins de 26 h ; le SLA de fraîcheur reste le garde-fou à ne pas dégrader.")
QA("RED et USE : de quoi s'agit-il ?",
   "Deux grilles pour choisir les panneaux. RED pour les pipelines : Rate (runs, lignes/s), Errors (échecs, "
   "rejets), Duration. USE pour les ressources : Utilization (cœurs utilisés), Saturation (apps en attente, "
   "file du pool), Errors (executors perdus).")
QA("Pourquoi décrire les tableaux de bord en Terraform plutôt qu'à la souris ?",
   "Le code est relu comme du code, versionné et rejouable : la même plateforme se recrée chez un client ou en "
   "test. terraform plan montre les changements avant de les appliquer et révèle toute modification manuelle "
   "(dérive).")

H2("8.5 Collecte, qualité et RGPD (rappels)")
QA("Pourquoi écrire dans un .tmp puis renommer ?",
   "Le renommage est atomique : un lecteur ne voit jamais un fichier à moitié écrit. Un plantage laisse un "
   ".tmp orphelin, jamais un fichier final corrompu.")
QA("Quel est votre seuil bloquant qualité, et pourquoi ?",
   "customer_id non nul (mostly = 1.0) : sans identifiant, impossible de relier les commandes, la source est "
   "cassée. Les autres anomalies (emails, pays, dates) sont corrigeables en silver : seuils de 0,97 à 0,98 "
   "qui servent d'alarme sans bloquer.")
QA("Une donnée pseudonymisée est-elle encore personnelle ?",
   "Oui (considérant 26 du RGPD) : avec le sel ou par croisement de quasi-identifiants, on peut "
   "ré-identifier. Seule une donnée réellement anonymisée sort du RGPD. Le k-anonymat aide à y tendre.")
