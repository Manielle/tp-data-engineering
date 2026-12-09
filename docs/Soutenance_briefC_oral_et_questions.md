# Soutenance brief C – FinOps : texte de l’oral et questions

Manouk · Florie · Glécia — 10 minutes, 10 slides

## Déroulé

| # | Slide | Qui parle | Durée | Fin à |
|---|---|---|---|---|
| 1 | Couverture | Glécia | 0:30 | 0:30 |
| 2 | La demande | Glécia | 0:40 | 1:10 |
| 3 | Le pipeline | Glécia | 0:50 | 2:00 |
| 4 | L’unité de coût | Glécia | 0:50 | 2:50 |
| 5 | Les quatre profils | Manouk | 1:10 | 4:00 |
| 6 | Le gain | Manouk | 0:50 | 4:50 |
| 7 | Diagnostic | Manouk | 1:10 | 6:00 |
| 8 | Contention | Florie | 1:10 | 7:10 |
| 9 | Pilotage | Florie | 1:10 | 8:20 |
| 10 | Recommandation et conclusion | Florie | 1:00 | 9:20 |

## Texte de l’oral

### Slide 1 · Couverture — Glécia (0:30)

Bonjour. Nous sommes Manouk, Florie et Glécia, et nous avons choisi le brief C : le pilotage FinOps du pipeline ShopFlow. En dix minutes, nous allons vous montrer comment nous avons mesuré le coût du traitement, comment nous l’avons réduit, et comment nous le surveillons dans la durée. Je présente le contexte, Manouk les résultats, et Florie le pilotage et notre recommandation.

### Slide 2 · La demande — Glécia (0:40)

La DSI nous fixe un objectif chiffré : réduire de 30 % le coût du traitement quotidien. Avec une contrainte forte : on ne doit dégrader ni la qualité des données, ni leur fraîcheur. La table gold doit toujours avoir moins de 26 heures. Les livrables attendus sont une mesure avant et après, une configuration recommandée, et de quoi surveiller le coût : un tableau de bord et une alerte de budget.

### Slide 3 · Le pipeline — Glécia (0:50)

Voici le pipeline. Airflow orchestre chaque jour la collecte depuis une API OAuth2 paginée et depuis PostgreSQL en incrémental, puis les contrôles qualité et la pseudonymisation. Ensuite, Airflow lance Spark, qui construit la gold, chargée dans l’entrepôt en modèle en étoile : 492 903 ventes. C’est l’étape Spark, en orange, qui concentre le coût. En bas, la chaîne d’observabilité : le job pousse ses métriques vers la Pushgateway, Prometheus les collecte, et Grafana les affiche.

### Slide 4 · L’unité de coût — Glécia (0:50)

Pour mesurer un coût, il faut d’abord une unité. Nous avons choisi le cœur-seconde réservé : le nombre de cœurs réservés multiplié par la durée du job. Par exemple, en production : deux cœurs pendant 76 secondes, soit 153 cœurs-secondes. C’est proche de la facturation cloud, où l’on paie ce qu’on réserve, même inutilisé. Notre démarche : une configuration de référence, quatre profils Spark sur exactement les mêmes données, et deux mesures croisées, l’API du History Server et les métriques du job. Manouk va vous montrer les résultats.

### Slide 5 · Les quatre profils — Manouk (1:10)

Merci Glécia. Voici les quatre profils, chacun sur le même job. La barre représente le coût. Notre référence, sous_dimensionne, coûte 482 cœurs-secondes. Le profil equilibre, en orange, ne coûte que 99 : c’est le moins cher. À l’opposé, trop_de_partitions coûte 3 070, trente et une fois plus. Enfin, memoire_contrainte coûte 296 : il a autant de cœurs qu’equilibre, mais il est trois fois plus lent. Ce qui nous frappe : le moins cher est aussi le plus rapide. On ne gagnait pas en économisant des ressources, on gagnait en les utilisant bien.

### Slide 6 · Le gain — Manouk (0:50)

Le résultat principal : moins 79 %. On passe de 482 à 99 cœurs-secondes, alors que la DSI demandait moins 30 %. Le job est aussi 9,8 fois plus rapide : 49 secondes au lieu de 482. Et nous avons vérifié les garde-fous : les quatre profils produisent exactement les mêmes 492 903 commandes valides, il n’y a aucun doublon dans l’entrepôt après deux exécutions, et les contrôles qualité sont inchangés.

### Slide 7 · Diagnostic — Manouk (1:10)

Pourquoi ces écarts ? Sous_dimensionne ne réserve qu’un cœur sur deux, la moitié de la machine dort, et ses 200 partitions donnent des tâches de 5 millisecondes. Trop_de_partitions lance 2 000 tâches par étape : chacune ne calcule que 3 millisecondes mais paie un coût fixe de planification bien plus élevé, et le ramasse-miettes monte à 16 secondes. Memoire_contrainte n’a que 64 Mo de mémoire de travail : Spark déverse 560 Mo sur disque. Le job ralentit, mais il ne plante pas. Notre règle : environ une partition par 128 Mo de shuffle, deux à quatre fois le nombre de cœurs, puis on laisse AQE ajuster. Florie va vous parler de la contention et du pilotage.

### Slide 8 · Contention — Florie (1:10)

Merci Manouk. Notre worker n’a que deux cœurs, et chaque job les veut tous. Sans pool, deux jobs partent en même temps : le second est en running dans Airflow, mais en attente côté Spark, avec zéro cœur. Il occupe un slot, son timeout tourne, et il coûte 258 cœurs-secondes au lieu de 131. Avec le pool spark_pool d’un seul slot, le second job attend dans Airflow, en scheduled : rien n’est réservé, aucun surcoût. Et nous l’avons vécu en vrai : un run bloqué 18 minutes derrière un autre job a coûté 2 127 cœurs-secondes, et notre alerte de budget s’est déclenchée.

### Slide 9 · Pilotage — Florie (1:10)

Justement, le pilotage. À chaque exécution, le job calcule son coût et le pousse vers la Pushgateway : un job batch se termine avant que Prometheus ne passe le collecter, la Pushgateway garde la dernière valeur. Le tableau de bord Grafana met côte à côte le coût, le gain par rapport à la référence, l’âge de la gold et la qualité, pour ne jamais gagner de l’argent au prix de données en retard. L’alerte se déclenche si le coût dépasse 250 cœurs-secondes pendant cinq minutes. Gravité warning : un ticket en heures ouvrées, pas une astreinte de nuit. Nous avons observé son cycle complet : en attente, déclenchée pendant l’incident, puis revenue à la normale au run suivant, à 153.

### Slide 10 · Recommandation et conclusion — Florie (1:00)

Notre recommandation : le profil equilibre en production. Deux executors d’un cœur, huit partitions de shuffle avec AQE, et tous les jobs Spark dans le pool. Nos limites : un seul run par profil, il faudrait la médiane de plusieurs runs ; le cœur-seconde ignore la mémoire et le stockage ; et le lab et la production écrivent sous le même label dans Prometheus, il faut ajouter un label d’environnement. En résumé : moins 79 % de coût, sans rien dégrader, et une surveillance qui a déjà prouvé son utilité. Merci de votre attention, place à vos questions.

## Questions que le prof peut poser

### Démarche et coût

**Q. Pourquoi le cœur-seconde plutôt qu’un coût en euros ?** → *Glécia*

C’est l’unité que le job peut calculer lui-même, sans dépendre d’un tarif. Elle est proportionnelle à la facture cloud (vCPU × heure) : pour passer en euros, on multiplie par le prix d’un vCPU-heure.

**Q. Votre coût compte aussi le temps d’attente : n’est-ce pas injuste ?** → *Glécia*

C’est voulu : des cœurs réservés qui attendent sont payés quand même. La limite : pendant l’attente, seul le driver est réellement alloué, donc on surestime un peu. C’est pour ça qu’on recoupe avec le History Server.

**Q. Un seul run par profil, est-ce représentatif ?** → *Florie*

Non, c’est notre première limite. Les écarts sont si grands (1 à 31) que la conclusion tient, mais il faudrait la médiane de plusieurs runs, sur une machine non partagée.

**Q. Le gain de 79 % est sur le lab ; et en production ?** → *Manouk*

En production, le job écrit aussi le modèle en étoile : environ 153 cœurs-secondes, soit environ −68 % par rapport à la référence. L’objectif de −30 % reste largement atteint.

### Spark

**Q. Comment choisissez-vous le nombre de partitions ?** → *Manouk*

Volume de shuffle ÷ 128 Mo, arrondi à un multiple du nombre de cœurs, entre 2 et 4 fois les cœurs. Ici 110 à 150 Mo de shuffle et 2 cœurs, donc 8 partitions déclarées, que AQE ramène à 3.

**Q. Qu’est-ce que AQE apporte ?** → *Manouk*

L’Adaptive Query Execution réoptimise entre deux étapes avec les vraies tailles : elle fusionne les partitions trop petites, gère le déséquilibre et peut passer en broadcast join.

**Q. Qu’est-ce que le spill, et pourquoi le job n’a pas planté ?** → *Manouk*

Quand un tri ou une agrégation ne tient pas en mémoire, Spark écrit sur disque et relit. C’est lent mais sûr. Un plantage (OOM) arrive si un seul objet ou une seule partition ne tient pas du tout.

**Q. Comment calculer la mémoire disponible d’un executor ?** → *Manouk*

300 Mo réservés, puis (mémoire − 300) × spark.memory.fraction pour la mémoire unifiée. Pour memoire_contrainte : (512 − 300) × 0,3 ≈ 64 Mo, partagés entre 2 tâches.

### Orchestration

**Q. À quoi sert un pool Airflow ? Pourquoi 1 slot ?** → *Florie*

Un pool limite le nombre de tâches simultanées sur une ressource partagée. 1 slot parce que le cluster ne peut faire tourner qu’un job gourmand à la fois : le second attend dans Airflow sans rien réserver.

**Q. Différence entre retries et execution_timeout ?** → *Florie*

retries relance une tâche en échec (panne passagère). execution_timeout tue une tâche trop longue, qui serait sinon bloquée indéfiniment. Les deux se combinent : un timeout compte comme un échec, donc il peut être relancé.

**Q. Que se passe-t-il si un job attend en WAITING sans pool ?** → *Florie*

Airflow le voit running : le slot est pris, le driver consomme de la mémoire et son execution_timeout tourne. Il peut échouer par timeout sans avoir calculé une seule ligne.

**Q. Votre pipeline est-il idempotent ? Comment le prouvez-vous ?** → *Glécia*

Oui : relancer le même run donne le même résultat. L’écriture en bronze est atomique (fichier .tmp puis renommage) et le chargement remplace les données au lieu de les ajouter. Preuve : après deux runs, fact_sales a 492 903 lignes pour 492 903 commandes distinctes.

**Q. Pourquoi le sensor est-il en mode reschedule ?** → *Glécia*

En mode poke, il garde son slot pendant toute l’attente. En reschedule, il libère son slot entre deux vérifications. Encore mieux : un opérateur différable, qui confie l’attente au triggerer.

### Observabilité

**Q. Pourquoi une Pushgateway ?** → *Florie*

Prometheus fonctionne en pull : il vient chercher les métriques. Un job batch peut se terminer avant son passage. Le job pousse donc ses métriques vers la Pushgateway, qui les garde et que Prometheus collecte.

**Q. Counter ou gauge pour vos métriques de coût ?** → *Florie*

Gauge : c’est la valeur du dernier run, qui peut monter ou baisser. Un counter ne fait que croître (nombre d’échecs, de lignes traitées depuis le début) et s’utilise avec rate() ou increase().

**Q. Différence entre rate() et increase() ?** → *Florie*

rate() donne la vitesse moyenne par seconde sur la fenêtre ; increase() donne l’augmentation totale sur la fenêtre. Les deux s’appliquent à un counter et gèrent ses remises à zéro.

**Q. Pourquoi le seuil de 250 et le « pendant 5 min » ?** → *Florie*

250 laisse de la marge au-dessus d’un run normal (≈ 153) tout en restant sous la moitié de la référence (482). Le « pendant 5 min » évite qu’un pic isolé déclenche l’alerte.

**Q. Pourquoi gravité warning et pas critical ?** → *Florie*

Convention du cours : critical réveille l’astreinte jour et nuit, warning crée un ticket en heures ouvrées. Un dépassement de budget ne casse pas le service : ça se traite le lendemain.

**Q. Attention à la cardinalité des labels : en quoi est-ce un risque ?** → *Glécia*

Chaque combinaison de labels crée une série. Un label comme run_id ou user_id ferait exploser le nombre de séries. Nous n’utilisons que profile (quelques valeurs).

### Limites

**Q. Quelle est la limite la plus gênante de votre instrumentation ?** → *Florie*

Le lab et la production poussent sous le même label profile="equilibre" et s’écrasent dans Prometheus. Correction : ajouter un label env=prod/lab dans la grouping key.

**Q. Que feriez-vous ensuite pour réduire encore le coût ?** → *Manouk*

Mettre en cache le DataFrame enriched, supprimer les count() de contrôle (relectures complètes), traiter en incrémental par partition de date au lieu de recalculer 30 jours.
