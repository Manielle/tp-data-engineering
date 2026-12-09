# Brief C — Préparer l’oral à deux

Les diapositives **72 et 73** donnent le brief et les preuves attendues. La **76** guide les explications en quatre étapes. La soutenance se fait dans Airflow, PostgreSQL et Grafana, avec **4 minutes de démo** puis **3 minutes de questions individuelles**.

## Démo de 4 minutes

| Temps | Écran | Ce qu’on dit |
|---|---|---|
| 0:00–0:25 | Graphe `shopflow_pipeline` | « La DSI veut réduire de 30 % le coût de la construction de notre étoile. On mesure le calcul Spark en cœurs-secondes grâce à un test avant/après sur le même lot. » |
| 0:25–1:10 | Airflow, collecte et qualité | « On récupère les clients par API, le catalogue via PostgreSQL et les commandes par CSV. Les erreurs temporaires sont relancées. On bloque un lot CRM inutilisable, on dédoublonne et on pseudonymise l’e-mail. La date de naissance devient une tranche d’âge. » |
| 1:10–1:55 | DAG vert et `fact_sales` dans PostgreSQL | « Airflow orchestre les tâches et Spark fait le calcul. Le pool limite les soumissions simultanées. Le grain est une commande par ligne. On vérifie le nombre de lignes et le nombre de commandes distinctes, et un rejeu remplace les données déjà chargées. » |
| 1:55–2:55 | Run `shopflow_finops`, puis panneaux Avant / Après | « Dans le benchmark, les deux profils construisent la même étoile. La référence du TP4 utilise un seul cœur et beaucoup de partitions. Le candidat emploie les deux cœurs du worker et ajuste le plan avec AQE. Avant de publier les chiffres, on compare les faits, les dimensions et le nombre de lignes valides. » |
| 2:55–4:00 | Grafana, puis [Prometheus Alerts](http://localhost:9090/alerts) | « Le coût mesuré passe de 2 709,84 à 753,35 cœurs-secondes, soit 72,2 % de réduction. Les deux profils valident 9 871 ventes et les cinq tables de l’étoile sont équivalentes. Prometheus lit ces métriques dans Pushgateway. Un gain sous 30 % pendant cinq minutes déclenche un warning à examiner en heures ouvrées. » |

Pour la preuve SQL, affichez ensemble les deux nombres dans le terminal.

```powershell
docker compose exec -T postgres psql -U dwh -d dwh -c "SELECT count(*) AS ventes, count(DISTINCT order_id) AS commandes_distinctes FROM fact_sales;"
```

Le premier binôme qui parle peut présenter collecte et orchestration. L’autre peut présenter Spark et observabilité. Chacun doit aussi savoir expliquer les deux sujets de l’autre pour les questions individuelles.

## Questions probables et réponses à dire avec vos mots

**Pourquoi utiliser les cœurs-secondes ?** On compare les profils en tenant compte du temps et des ressources réservées. Deux cœurs pendant 100 secondes donnent 200 cœurs-secondes. C’est une approximation du coût calcul. Une facture dépend aussi de la mémoire, du stockage, du réseau et de la tarification.

**Comment prouvez-vous que le gain ne vient pas d’un travail en moins ?** Les deux runs prennent les mêmes sources préparées et exécutent le même programme avec `--star`. Je compare les volumes lus et valides, le grain des tables et leurs valeurs. Le DAG ne publie le gain que si ces contrôles passent.

**Pourquoi un seul cœur peut coûter plus cher ?** Le job dure plus longtemps. En plus, avec 200 petites partitions, Spark passe du temps à lancer et suivre les tâches. Le coût est un produit. Doubler les cœurs peut le réduire si la durée baisse de plus de la moitié.

**À quoi sert AQE ?** Spark peut ajuster son plan après avoir vu les volumes réels, par exemple regrouper de petites partitions. Dans ce projet on compare des profils complets. Pour isoler l’effet d’AQE, je referais des essais en changeant un seul réglage.

**Comment retenter un run sans compter deux fois les ventes ?** Les fichiers de la gold sont remplacés, puis les tables de l’entrepôt sont rechargées. On compare le nombre de ventes et de commandes distinctes après le rejeu. Pour les produits, le watermark n’avance qu’après l’écriture en silver.

**Quel est le lien entre le pool et les executors ?** Le pool Airflow limite les soumissions simultanées. Spark attribue ensuite les cœurs et la mémoire à chaque executor. Si les deux jobs étaient soumis ensemble, l’un pourrait attendre dans Spark alors que son driver tournerait déjà côté Airflow.

**Quelle différence entre une relance HTTP et une relance Airflow ?** La relance HTTP retente une requête précise quand le CRM renvoie 429 ou une erreur serveur temporaire. Airflow peut relancer toute la tâche si celle-ci finit en échec.

**Pourquoi garder `customer_id` en silver ?** Il sert à relier la fiche client à ses commandes. Les champs directement identifiants sont retirés ou protégés. La conservation d’une clé de jointure justifie de limiter l’accès à silver.

**Pourquoi un warning ?** La réduction du coût est l’objectif de ce benchmark. Un gain inférieur à 30 % demande une analyse par la DSI, tandis qu’un incident de disponibilité des données relèverait d’une alerte séparée.

**Avez-vous diminué la facture en production ?** On a comparé deux configurations sur le lot du lab, avec `sous_dimensionne` choisi comme référence du TP4. Pour une estimation de production, on prendrait le profil réellement utilisé, plusieurs mesures et un volume représentatif, puis on vérifierait aussi la fraîcheur.
