# Analyses rédigées à partir des mesures réelles (History Server, 09/12/2026, mode allégé 2 cœurs / 2 Go).
# Exécuté par build_pdf_complet.py : définit ANALYSE_TP4, ANALYSE_CONT, RECO_TP4, RESULTATS_BRIEF.

ANALYSE_TP4 = [
    "<b>1. Pourquoi sous_dimensionne est-il lent ?</b> Il ne réserve qu'<b>un seul cœur</b> "
    "(cores.max = 1) alors que le worker en a deux : la moitié de la machine reste inutilisée. En plus, "
    "200 partitions de shuffle sans AQE pour seulement ≈ 140 Mo de shuffle produisent des tâches de "
    "<b>5 ms</b> en médiane : le coût d'ordonnancement de chaque tâche dépasse son travail utile. "
    "Résultat : 482 s, soit <b>9,8 fois plus lent</b> que equilibre (49 s).",
    "<b>2. trop_de_partitions : des tâches de 3 ms, et pourtant le job le plus lent (1 535 s, 31 fois "
    "equilibre).</b> Avec 2 000 partitions par shuffle, chaque stage lance 2 000 tâches sur 2 cœurs, soit "
    "1 000 vagues. Chaque tâche paie un coût fixe (planification par le driver, sérialisation, ouverture de "
    "2 000 petits fichiers de shuffle) bien supérieur à ses 3 ms de calcul. Le GC monte aussi à <b>16 s</b> "
    "(10 fois les autres profils), à cause des milliers d'objets de suivi des tâches. <b>Règle proposée</b> : "
    "partir du volume de shuffle ÷ 128 Mo (ici 107 à 141 Mo selon le profil, donc 1 à 2 partitions), arrondir au multiple du nombre "
    "de cœurs, rester entre 2 et 4 fois le nombre de cœurs, puis activer AQE qui fusionne les partitions "
    "trop petites. C'est ce que fait equilibre : 8 partitions déclarées, ramenées à 3 par AQE.",
    "<b>3. memoire_contrainte : le spill.</b> L'executor n'a que 512 Mo, avec spark.memory.fraction = 0,3 : "
    "(512 − 300) × 0,3 ≈ 64 Mo de mémoire unifiée pour 2 tâches simultanées, et seulement 2 partitions de "
    "shuffle, donc de grosses partitions. Les tris et agrégations ne tiennent pas en mémoire : Spark "
    "<b>déverse sur disque</b> (spill : 560 Mo en mémoire sérialisée, 135 Mo écrits sur disque). Le job "
    "<b>n'a pas échoué</b> (pas d'OOM) : le spill ralentit sans casser. Il dure 148 s, <b>3 fois equilibre</b> "
    "avec le même nombre de cœurs. Le GC reste modéré (1,1 s, 1,7 % du temps des tâches) : la pression "
    "mémoire se manifeste ici par le spill plutôt que par le GC.",
    "<b>4. Le plus rapide est-il le moins coûteux ?</b> Ici, oui : equilibre est à la fois le plus rapide "
    "(49 s) et le moins cher (<b>99 cœurs-secondes</b>, contre 482 pour sous_dimensionne, qui n'utilise "
    "pourtant qu'un cœur). Ce n'est pas une règle : un profil qui doublerait les cœurs pour gagner 10 % de "
    "temps coûterait plus cher. Ce qui compte, c'est cœurs réservés × durée, pas la durée seule. "
    "memoire_contrainte montre l'inverse : même nombre de cœurs qu'equilibre, mais 3 fois plus cher, car "
    "plus lent.",
    "<b>Anatomie</b> : 18 jobs pour les profils sans AQE, 29 pour equilibre (avec AQE, chaque stage de "
    "shuffle devient un job séparé pour être réoptimisé), 62 pour le pipeline de production qui écrit en "
    "plus le modèle en étoile (--star).",
]

# Journal réel de lab_spark_contention (relevé toutes les ≈ 12 s, heures UTC)
ANALYSE_CONT = [
    "Relevé réel, toutes les 12 secondes environ, de l'état du cluster Spark (port 8088) et des tâches "
    "Airflow pendant lab_spark_contention. Chaque job demande les 2 cœurs du worker (profil gourmand).",
    "TABLE_CONT",
    "<b>1. Phase 1, sans pool.</b> Les deux tâches démarrent ensemble. <b>job_b</b> obtient les 2 cœurs ; "
    "<b>job_a</b> reste en <b>WAITING avec 0 cœur</b> côté Spark pendant environ 1 min 10, mais il est "
    "<b>running</b> côté Airflow : il occupe un slot, son driver est lancé et consomme déjà de la mémoire "
    "dans le conteneur airflow, et son execution_timeout tourne alors qu'il ne calcule rien. Vu "
    "d'Airflow, rien ne distingue un job qui travaille d'un job qui attend.",
    "<b>2. Phase 2, avec le pool spark_pool (1 slot).</b> job_c prend l'unique place du pool et tourne. "
    "<b>job_d</b> reste à l'état <b>scheduled</b> dans Airflow (en attente d'une place dans le pool) : "
    "<b>aucun driver n'est lancé, rien n'est réservé côté Spark</b>, et l'attente est visible et "
    "priorisable dans Airflow. job_d démarre dès que job_c libère la place.",
    "<b>Bilan</b> : les deux phases durent à peu près autant (≈ 2 min 20 et ≈ 2 min 30), car le cluster ne "
    "peut de toute façon exécuter qu'un job à la fois. Le pool ne rend pas le travail plus rapide : il "
    "supprime le <b>gaspillage</b> (driver inutile, slot occupé, timeout qui court) et rend l'attente "
    "visible. La phase 1 gaspille le plus. Les métriques poussées le chiffrent : <b>job_a, qui a attendu, "
    "affiche 258 cœurs-secondes contre 131 pour job_b</b>, pour exactement le même travail. Avec le pool, "
    "job_c et job_d coûtent 120 et 123. (Limite : notre formule cœurs × durée compte aussi le temps "
    "d'attente, pendant lequel seul le driver est réellement alloué ; elle surestime un peu, mais c'est "
    "bien du temps de plateforme payé pour rien.)",
    "<b>Cas réel observé pendant la journée</b> : le job du pipeline relancé par un Clear est resté "
    "WAITING ≈ 18 min derrière trop_de_partitions (qui, lui, n'utilise pas le pool). Il a coûté 2 127 "
    "cœurs-secondes au lieu d'≈ 160, et l'alerte de budget FinOps s'est déclenchée. Leçon : le pool ne "
    "protège que les tâches qui l'utilisent ; tous les jobs Spark d'un même cluster doivent y passer.",
]
TABLE_CONT_ROWS = [
    ["11:38:53", "0 / 2", "—", "job_a, job_b : running"],
    ["11:39:07 → 11:39:57", "2 / 2", "job_b RUNNING (2 c) · <b>job_a WAITING (0 c)</b>", "job_a, job_b : <b>running</b>"],
    ["11:40:11 → 11:41:00", "2 / 2", "job_a RUNNING (2 c)", "job_b success · job_a running"],
    ["11:41:13 → 11:42:17", "2 / 2", "job_c RUNNING (2 c)", "job_c running · <b>job_d scheduled</b>"],
    ["11:42:30 → 11:43:34", "2 / 2", "job_d RUNNING (2 c)", "job_c success · job_d running"],
    ["11:43:45", "0 / 2", "—", "toutes en success"],
]

RECO_TP4 = [
    "<b>Recommandation : le profil equilibre pour la production de ShopFlow.</b>",
    "<b>Performance</b> : 49 s sur le lab, 80 à 90 s pour le pipeline complet avec le modèle en étoile, "
    "pour ≈ 500 000 commandes. Le SLA de fraîcheur (gold de moins de 26 h) est tenu avec une marge énorme.",
    "<b>Coût</b> : 99 cœurs-secondes sur le lab, ≈ 160 à 175 en production : <b>−79 %</b> par rapport à la "
    "configuration de référence sous_dimensionne (482), et −97 % par rapport à trop_de_partitions (3 070). "
    "L'objectif de −30 % du brief C est largement dépassé.",
    "<b>Robustesse</b> : aucun spill, GC à 1,4 % du temps des tâches, aucune tâche en échec. AQE ajuste "
    "seul le nombre de partitions si le volume change, ce qui évite de retoucher la configuration.",
    "<b>Réglages</b> (mode allégé) : 2 executors × 1 cœur × 768 Mo, cores.max = 2, "
    "spark.sql.shuffle.partitions = 8 (4 × cœurs) avec AQE activé. En mode standard (4 cœurs / 3 Go) : "
    "2 executors × 2 cœurs × 1 Go, 16 partitions.",
    "<b>Conditions</b> : garder le pool spark_pool (1 slot) pour qu'aucun autre job ne lui prenne ses cœurs : "
    "le run resté en attente derrière trop_de_partitions a coûté 2 127 cœurs-secondes, 13 fois plus que la "
    "normale. Si le volume est multiplié par 10, refaire la mesure : la règle des 128 Mo par partition "
    "donnera le nouveau point de départ.",
]

RESULTATS_BRIEF = [
    "<b>Coût de référence</b> (profil sous_dimensionne : 1 cœur, 200 partitions, sans AQE) : "
    "<b>482 cœurs-secondes</b> par run.",
    "<b>Coût optimisé</b> (profil equilibre : 2 cœurs, 8 partitions, AQE) : <b>99 cœurs-secondes</b> sur "
    "le lab, soit <b>−79 %</b>. Objectif de −30 % atteint, avec un job 9,8 fois plus rapide.",
    "<b>Garde-fous vérifiés</b> : mêmes 492 903 commandes valides en sortie pour les 4 profils "
    "(métrique rows_valid identique), contrôles qualité inchangés, gold fraîche.",
    "<b>Ce que la mesure a révélé</b> : le coût dépend aussi de l'environnement. Le même job equilibre, "
    "bloqué 18 min derrière un autre job faute de cœurs, a coûté 2 127 cœurs-secondes. L'alerte de budget "
    "est passée en <i>Pending</i>, puis en <i>Firing</i> : c'est exactement le cas qu'elle doit signaler. "
    "Le run suivant, sans contention, a coûté 153 cœurs-secondes (76,6 s × 2 cœurs) et l'alerte est "
    "revenue à <i>Normal</i> : cycle complet observé. Protection : le pool spark_pool côté Airflow.",
    "<b>Limite de l'instrumentation</b> : le lab et la production poussent leurs métriques sous le même "
    "label profile=\"equilibre\", et s'écrasent. Amélioration : ajouter un label de contexte (dag_id ou "
    "env=prod/lab) dans la grouping_key de la Pushgateway.",
]
