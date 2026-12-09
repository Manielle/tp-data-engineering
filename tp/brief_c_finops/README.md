# ShopFlow — Brief C FinOps

**Objectif DSI** — réduire d’au moins **30 %** le coût Spark de construction de l’étoile, à qualité comparable. Le coût indicatif est la durée de traitement multipliée par le plafond de cœurs du job. Nous prenons le profil `sous_dimensionne` comme **référence expérimentale du TP4** et `equilibre` comme candidat. Le pipeline du lab utilise déjà `equilibre` par défaut. La comparaison mesure donc le gain entre deux configurations du benchmark.

## Architecture et grain

L’API CRM, PostgreSQL et les CSV alimentent bronze. Le DAG [ShopFlow](../../dags/shopflow_pipeline.py) relance les appels temporaires, fusionne les produits en incrémental et attend le marqueur de dépôt des commandes. Silver nettoie les données clients, remplace l’e-mail par une empreinte et réduit la date de naissance à une tranche d’âge. Le contrôle `check_no_pii` vérifie les champs directement identifiants. Le DAG bloque si un identifiant client manque ou si le lot CRM contient moins de 1 000 lignes, car la jointure client ne serait pas fiable.

Spark produit `fact_sales`, au grain **une commande par `order_id` dans le lab**, et quatre dimensions (date, client, produit, canal). `load_dwh` publie l’étoile PostgreSQL et remplace les tables alimentées pour éviter l’accumulation lors d’un rejeu. Sur le lot disponible pour la démo, PostgreSQL compte **9 871 lignes et 9 871 commandes distinctes**.

## Mesure avant et après

Le [DAG de comparaison](../../dags/shopflow_finops.py) construit deux étoiles séparées à partir des entrées ShopFlow déjà collectées. Le pool évite que les deux jobs se disputent les cœurs. Sur le worker allégé, la référence utilise un cœur, 200 partitions de shuffle et AQE désactivé. Le candidat utilise deux cœurs au total, huit partitions initiales et AQE activé. Chaque passage enregistre sa durée et les volumes lus et valides.

La tâche finale trie les cinq tables par leur clé, vérifie les clés non nulles et uniques, puis compare les cellules des deux étoiles. Elle compare aussi les volumes lus et valides. Une différence fait échouer le contrôle avant publication. Le gain est calculé par `100 × (coût avant − coût après) / coût avant`. Les travaux exploratoires du TP4 donnaient 1 204,6 et 392,7 cœurs-secondes, soit 67,4 % de réduction sur les agrégats. Le chiffre de l’étoile est celui du DAG FinOps, qui active `--star` des deux côtés.

**Résultat du 9 décembre** — le DAG et le contrôle de l’étoile sont en succès. Le coût passe de **2 709,84 à 753,35 cœurs-secondes**, soit **72,2 % de réduction** sur le lot mesuré. Les deux jobs lisent **10 036 lignes** et en valident **9 871**. Le premier essai de référence a dépassé son délai. Le résultat vient de la seconde tentative terminée.

## Observabilité et limites

Les deux coûts sont poussés à Pushgateway, lus par Prometheus et affichés dans [Grafana](http://localhost:3000/d/shopflow-finops-tp5). Le tableau de bord affiche aussi le gain, le volume validé et l’âge du dernier benchmark. Une alerte DSI de niveau `warning` signale un gain sous 30 % pendant cinq minutes. Le contact `dsi-finops@example.invalid` est fictif et figure dans la règle.

En production, nous comparerions au profil effectivement en service avec des snapshots d’entrée, plusieurs exécutions, un volume représentatif et une mesure du coût facturé. Le contrôle en pandas est prévu pour le petit lot du lab. À grande échelle, nous comparerions les sorties avec une requête distribuée. Le coût calculé concerne le job Spark, tandis que le temps de bout en bout doit être suivi séparément.

**Dossier de rendu** — [DAG FinOps](../../dags/shopflow_finops.py) · [PromQL](promql.md) · [export Grafana](../../config/grafana/dashboards/shopflow-finops-tp5.json) · [règle d’alerte](../../config/prometheus/alerts-finops.yml) · [script oral](oral.md).

Ces fichiers s’utilisent dans le lab DE-LAB, qui fournit Docker Compose, `shopflow_lib`, les données ShopFlow et les services Spark, Airflow et PostgreSQL.
