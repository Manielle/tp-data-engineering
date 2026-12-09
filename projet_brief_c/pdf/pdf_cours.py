# Chapitre « Repères du cours » : synthèse du support SUPPORT_Data engineering_M2.pptx.
# Exécuté (exec) par build_pdf_complet.py juste après la vue d'ensemble.

C = lambda s: f"<font face='Consolas'>{s}</font>"   # noqa: E731

H1("Repères du cours")
P("Synthèse des notions du support de cours (chapitres 1 à 6) utilisées dans les TP. Les 6 compétences "
  "visées : expliquer les concepts clés (ETL/ELT, Lambda/Kappa, médaillon, étoile), collecter des sources "
  "hétérogènes de façon robuste, automatiser qualité et RGPD, orchestrer avec Airflow (retries, "
  "idempotence, pools), dimensionner un job Spark, superviser avec Prometheus et Grafana.")

H2("Le cycle de vie de la donnée")
P("Cinq étapes : <b>génération</b> (applications, capteurs, SaaS) → <b>ingestion</b> (API, CDC, fichiers, flux) "
  "→ <b>stockage</b> (lake, warehouse) → <b>transformation</b> (nettoyage, jointures, agrégats) → "
  "<b>exposition</b> (BI, IA, API). Avec des fondations transverses : sécurité et RGPD, gestion des données "
  "(qualité, catalogue), DataOps, <b>orchestration</b>, <b>observabilité</b>, <b>architecture et coûts (FinOps)</b>.")

H2("ETL ou ELT, batch ou streaming")
TABLE(["", "ETL", "ELT"], [
    ["Principe", "Transformer <b>avant</b> de charger (Spark, Python)", "Charger le brut, transformer <b>dans</b> l'entrepôt (SQL, dbt)"],
    ["Atout", "Données sensibles filtrées avant stockage", "Rejouable, simple à faire évoluer"],
    ["Contrainte", "Un moteur de calcul à opérer et dimensionner", "Coût de calcul et gouvernance portés par l'entrepôt"],
], [2.6, 7.2, 7.2])
P("ShopFlow est <b>hybride</b> : pseudonymisation avant le silver (ETL), agrégats calculés par Spark puis "
  "chargés dans l'entrepôt.")
TABLE(["Mode", "Latence", "Cas d'usage", "Outils"], [
    ["Batch", "heures → jour", "Reporting, entraînement de modèles, facturation", "Airflow + Spark, dbt"],
    ["Micro-batch", "secondes → minutes", "Tableaux de bord quasi temps réel", "Spark Structured Streaming"],
    ["Streaming", "millisecondes", "Fraude, IoT, recommandations en session", "Kafka, Flink"],
], [2.6, 3.2, 6.4, 4.8])
BL([
    "<b>Lambda</b> : une chaîne batch (résultat exact sur l'historique) + une chaîne de vitesse (vue "
    "récente), fusionnées au service. Inconvénient : deux codes à garder cohérents.",
    "<b>Kappa</b> : un seul flux ; recalculer = rejouer le log (Kafka). Exige un log rejouable et un moteur à état.",
    "Question préalable : la fraîcheur exigée justifie-t-elle un traitement continu, 24 h/24 ?",
])

H2("Stockage : warehouse, lake, lakehouse")
TABLE(["", "Data warehouse", "Data lake", "Lakehouse"], [
    ["Données", "structurées, schéma à l'écriture", "toutes, schéma à la lecture", "toutes, schéma géré"],
    ["Transactions", "ACID", "non (risque de « data swamp »)", "ACID (Delta, Iceberg, Hudi)"],
    ["Usages", "BI, SQL", "data science, archives, brut", "BI + IA sur la même copie"],
    ["Exemples", "Snowflake, BigQuery, Redshift", "S3 + Parquet, HDFS", "Databricks, Iceberg + Trino"],
], [2.6, 4.8, 4.8, 4.8])
P(f"Dans le kit : lac local {C('data/')} (Parquet) + entrepôt PostgreSQL {C('dwh')}. "
  "<b>Médaillon</b> : bronze (copie fidèle, datée, jamais modifiée) → silver (dédoublonné, typé, "
  "pseudonymisé) → gold (modèle en étoile, agrégats). La qualité, le coût et le nombre d'utilisateurs "
  "croissent de couche en couche.")

H2("Modélisation : étoile, flocon, SCD")
BL([
    "<b>Étoile</b> : dimensions dénormalisées, une jointure par axe, lecture BI simple. <b>Flocon</b> : "
    "dimensions normalisées, deux jointures ou plus par axe, moins de redondance.",
    "<b>Grain</b> de fact_sales : une ligne de commande. Les mesures dans le fait, le contexte dans les dimensions.",
    "<b>SCD</b> (dimension à évolution lente) : type 0 = on garde la valeur d'origine (date d'inscription) ; "
    "type 1 = on écrase (prix courant) ; type 2 = nouvelle ligne datée (valid_from, valid_to), historique complet.",
    "Le prix change demain : le CA d'hier ne bouge pas, car le prix de vente est dans le fait. "
    "La dimension ne porte que le prix courant (type 1).",
])

H2("Formats de fichiers")
P("<b>Parquet</b> (colonnaire, binaire, avec schéma) est le format de l'analytique : 5 à 10 fois plus petit "
  "qu'un CSV, on ne lit que les colonnes utiles (projection), et les statistiques min/max par bloc "
  "permettent de sauter les blocs inutiles. CSV et JSON servent aux échanges et aux API, Avro à "
  "l'ingestion (Kafka), Delta/Iceberg ajoutent l'ACID au-dessus de Parquet.")

H2("Les cinq propriétés d'un pipeline de production")
TABLE(["Propriété", "Définition", "Dans ShopFlow"], [
    ["Idempotent", "Rejouer un run donne le même état", "Overwrite de partition, full refresh transactionnel"],
    ["Incrémental", "Ne traiter que le nouveau", "Watermark products, partitions datées"],
    ["Atomique", "Jamais d'état partiel visible", f"Écriture {C('.tmp')} puis renommage, marqueur {C('_SUCCESS')}"],
    ["Reproductible", "Code, configuration et données versionnés", "Git, images Docker figées (DVC en option)"],
    ["Observable", "On sait qu'il a cassé avant l'utilisateur", "Métriques, tableaux de bord, alertes"],
], [3, 6.5, 7.5])
TABLE(["Extraction", "Principe", "Atout", "Limite"], [
    ["Full load", "Tout relire à chaque run", "Simple, capte les suppressions", "Coûteux sur gros volumes"],
    ["Incrémental", f"{C('WHERE updated_at > :dernier_max')}", "Léger, rapide", "Rate les DELETE"],
    ["CDC", "Lire le journal de la base (WAL, binlog)", "Tout est capté, quasi temps réel",
     "Outillage (Debezium, Kafka), droits DBA"],
], [2.6, 5.6, 4.4, 4.4])

H2("Airflow 3 : architecture et vocabulaire")
TABLE(["Composant", "Rôle"], [
    ["DAG processor", "Lit les fichiers DAG et les sérialise en base"],
    ["Scheduler", "Décide quelles tâches lancer"],
    ["Executor", "Envoie les tâches aux workers (Local, Celery, Kubernetes)"],
    ["Workers", "Exécutent les tâches, via la Task Execution API"],
    ["Triggerer", "Gère les attentes asynchrones des opérateurs différables (asyncio)"],
    ["API server", "Interface web, API REST"],
    ["Base de métadonnées", "PostgreSQL : état des runs, XCom, variables"],
], [4, 13])
TABLE(["Executor", "Principe", "Quand l'utiliser"], [
    ["LocalExecutor", "Processus sur la machine du scheduler", "Dev, petites équipes, kit de TP"],
    ["CeleryExecutor", "Workers permanents + broker (Redis)", "Charge régulière, latence faible"],
    ["KubernetesExecutor", "Un pod par tâche", "Charges hétérogènes, multi-équipes"],
    ["Managé (MWAA, Composer, Astro)", "Service géré", "Pas d'équipe plateforme dédiée"],
], [4.4, 6, 6.6])
P("Règle : <b>l'orchestrateur orchestre, il ne calcule pas</b>. Les gros traitements partent vers Spark, un "
  "entrepôt ou Kubernetes. Un <b>Asset</b> (donnée produite ou consommée) peut déclencher des DAG en aval. "
  "Un <b>opérateur différable</b> confie son attente au triggerer : des milliers d'attentes pour quelques Mo, "
  "sans occuper de slot.")

H2("Spark : le calcul des ressources")
TABLE(["Calcul", "Formule", "Exemple (worker 4 cœurs)"], [
    ["Nombre d'executors", f"{C('cores.max ÷ executor.cores')}", "4 ÷ 2 = 2"],
    ["Tâches en parallèle", "executors × cœurs par executor", "2 × 2 = 4"],
    ["Vagues de tâches", "partitions ÷ tâches parallèles", "16 ÷ 4 = 4"],
], [4, 6.5, 6.5])
BL([
    "executors × executor.memory (+ overhead) doit tenir dans la mémoire du worker, sinon l'application reste <i>WAITING</i>.",
    "Un cœur par executor gâche la mémoire réservée par chaque JVM ; plus de 5 cœurs par executor fait souffrir le GC et les I/O.",
    "Partitions : viser 100 à 200 Mo par partition (≈ 128 Mo), arrondi au multiple du nombre de cœurs, puis mesurer.",
])
P("<b>Mémoire d'un executor de 1 Go</b> : 300 Mo réservés ; mémoire unifiée = (1 024 − 300) × 0,6 ≈ 434 Mo, "
  "partagée entre exécution (≈ 217 Mo) et stockage (≈ 217 Mo) ; ≈ 290 Mo pour les objets utilisateur ; plus "
  "384 Mo d'<b>overhead</b> hors heap, soit un conteneur d'environ 1,4 Go. Quand l'exécution déborde : "
  "<b>spill</b> sur disque (lent mais le job continue) ; si le spill ne suffit plus : <b>OutOfMemoryError</b> ; "
  "<b>GC</b> au-delà de 10 % du temps : heap trop petit ou trop d'objets.")
TABLE(["Symptôme", "Où le voir", "Cause probable", "Remède"], [
    ["Une tâche dure 10 × la médiane", "Stages > Summary", "Data skew (C000042 = 15 %)", "Broadcast, AQE skewJoin, salting"],
    ["Spill élevé", "Stages > Spill", "Partitions trop grosses, mémoire faible", "Plus de partitions ou de mémoire"],
    ["Executor lost, OOM", "Executors, logs", "Heap ou overhead insuffisant", "memory, memoryOverhead, moins de cœurs"],
    ["GC &gt; 10 %", "Executors > GC Time", "Heap sous pression, cache excessif", "Moins de cache, plus de mémoire"],
    ["Application WAITING", "Spark Master, Grafana", "Ressources demandées &gt; disponibles", "cores.max, pools, files d'attente"],
    ["Milliers de tâches de quelques ms", "Stages", "Trop de partitions", "AQE coalesce, moins de partitions"],
], [3.8, 3.2, 4.8, 5.2])

H2("Observabilité")
BL([
    "<b>Monitoring</b> : « est-ce que ça marche ? ». <b>Observabilité</b> : « pourquoi ça ne marche pas, et qui est touché ? ».",
    "Trois signaux : <b>métriques</b> (valeurs numériques horodatées, peu coûteuses), <b>logs</b> (événements "
    "détaillés), <b>traces</b> (parcours d'une requête, OpenTelemetry, lignage OpenLineage).",
    "Quatre couches à superviser : <b>plateforme</b> (conteneurs, CPU, RAM, cibles UP), <b>exécution</b> "
    "(tâches, retries, pools), <b>données</b> (fraîcheur, volume, qualité), <b>coûts</b> (cœurs-secondes, "
    "réservé vs utilisé).",
])
TABLE(["Type", "Comportement", "Exemple", "Lecture PromQL"], [
    ["Counter", "Ne fait que croître (reset au redémarrage)", C("airflow_ti_failures"), "rate(), increase()"],
    ["Gauge", "Monte et descend", C("metrics_worker_coresFree"), "Valeur directe, avg, max"],
    ["Histogram", "Distribution dans des buckets", "durée des requêtes", "histogram_quantile()"],
    ["Summary", "Quantiles calculés côté client", C("airflow_task_duration"), "{quantile=\"0.5\"}"],
], [2.4, 5, 5, 4.6])
BL([
    "<b>Tableau de bord utile</b> : un public, une question, 6 panneaux au maximum en haut, unités et seuils "
    "colorés, lien vers le détail.",
    "<b>RED</b> pour les pipelines : Rate (runs, lignes/s), Errors (échecs, rejets), Duration (durées). "
    "<b>USE</b> pour les ressources : Utilization (cœurs utilisés), Saturation (apps en attente, file du "
    "pool), Errors (executors perdus).",
    "<b>SLI</b> = ce que l'on mesure (part des jours où la gold est prête avant 7 h) ; <b>SLO</b> = l'objectif "
    "interne (≥ 99 % sur 30 jours glissants) ; <b>SLA</b> = l'engagement contractuel (pénalité si non tenu).",
    "<b>Gravité</b> : critical = astreinte jour et nuit ; warning = ticket en heures ouvrées ; info = rapport hebdomadaire.",
    f"<b>Infrastructure as code</b> (Terraform) : on décrit l'état voulu ({C('.tf')}), {C('plan')} calcule les "
    f"actions, {C('apply')} les exécute. Idempotent et rejouable ; une modification manuelle apparaît au plan "
    f"suivant (dérive). Démo : {C('iac/main.tf')} crée un dossier et un tableau de bord Grafana.",
])

story.append(PageBreak())
