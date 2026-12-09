# DE-LAB : guide

Ce dépôt contient **toute la plateforme des TP** de deux modules du M2 DIA :

| Module | Durée | Fil rouge | Où travailler |
|---|---|---|---|
| **Data engineering** | 3 jours | ShopFlow alimente chaque jour un entrepôt de données à partir de 3 sources | `dags/`, `jobs/`, `sql/`, `tp/` |
| **Feature engineering & explicabilité** | 2 jours | prédire le départ (churn) des clients ShopFlow | tout se passe dans `ml/` |

Les deux modules partagent la même base (Docker, PostgreSQL, Prometheus, Grafana) mais sont
**indépendants** : le module 2 ne demande pas d'avoir terminé le module 1.

> **La règle d'or** : vous complétez des fonctions marquées `# TODO (TP)`, vous lisez le reste.
> Vous ne modifiez la configuration (`config/`, `docker/`, `docker-compose*.yml`, `.env`) que si un
> énoncé vous le demande (exception : changer un port
> occupé dans `.env`, voir `docs/CONNEXION_BDD_ET_PORTS.md`).

---

## 1. Installer et démarrer

### Prérequis
Docker Desktop avec **6 Go de RAM au minimum alloués à Docker** (8 Go et 4 CPU recommandés),
10 Go de disque libre. Si votre ordinateur n'a que 8 Go de RAM au total, utilisez le **mode allégé**.

### À faire
```bash
docker compose build                       # 5 à 10 min : construit les images de-lab/airflow et de-lab/spark
docker compose pull --ignore-buildable     # télécharge les images publiques (PostgreSQL, Grafana...)
```
`pull access denied for de-lab/...` signifie qu'une image n'a pas été construite : relancez `docker compose build`.

### Démarrer
```bash
docker compose up -d --build                         # module 1, mode standard
docker compose --env-file .env.light up -d --build   # module 1, mode allégé (ordinateur à 8 Go)
docker compose ps                                    # tous les services « running » (Airflow : ~1 min)
```
Module 2 : voir la section 5.

### Sous Windows : quel terminal ?
* Les commandes `curl` du TP1 existent en deux versions : bash (Git Bash, macOS, Linux) et PowerShell.
* PowerShell ne connaît pas la redirection `< fichier` : utilisez la variante `Get-Content ... |` donnée
  dans l'énoncé du TP3.
* Les commandes `docker compose exec ... bash -c "..."` des énoncés fonctionnent partout. Si vous
  écrivez vos propres commandes dans Git Bash, ne commencez jamais un argument par `/` : Git Bash le
  transforme en `C:/Program Files/Git/...`. Écrivez `bash -c "python /opt/..."` ou préfixez la commande
  par `MSYS_NO_PATHCONV=1`.

### Les interfaces (module 1)
| Interface | Adresse |
|---|---|
| Airflow | http://localhost:8080 |
| Spark Master / Worker | http://localhost:8088 · http://localhost:8089 |
| Spark UI (seulement pendant un job) | http://localhost:4040 |
| Spark History Server (jobs terminés) | http://localhost:18080 |
| Prometheus · Pushgateway | http://localhost:9090 · http://localhost:9091 |
| Grafana | http://localhost:3000 (admin / admin) |
| API CRM simulée | http://localhost:8000/health |
| PostgreSQL | localhost:5432 (shop/shop · dwh/dwh) |
| pgAdmin (explorer les bases, sans mot de passe) | http://localhost:5480 |

Un port est déjà utilisé sur votre poste (souvent 5432, par un PostgreSQL installé localement) ? Tous les
ports se changent dans `.env`, sans toucher au code : voir **`docs/CONNEXION_BDD_ET_PORTS.md`**, qui explique
aussi comment se connecter aux bases (psql, DBeaver, pgAdmin, VS Code, Python).

### Vérifier que tout fonctionne
```bash
docker compose exec airflow bash -c "python /opt/scripts/smoke_test.py"
```
Chaque contrôle `KO` affiche une piste. Envoyez la sortie si un contrôle reste en échec.

---

## 2. La carte du dépôt : à quoi sert chaque dossier ?

| Dossier / fichier | Rôle | Vous y touchez ? |
|---|---|---|
| `tp/` | **énoncés** du module 1 (TP0 à TP5, projet intégré) | vous les lisez |
| `docs/` | fiches pratiques : connexion aux bases, changement de port | vous les lisez |
| `dags/` | **pipelines Airflow** : *quand* et *dans quel ordre* les tâches tournent | TP3 (modifier un DAG) |
| `dags/shopflow_lib/` | **code métier** appelé par les DAG : extraction, qualité, chargement | **oui, TP1 et TP2** (`TODO`) |
| `jobs/` | **jobs Spark** : le *calcul lourd*, exécuté sur le cluster Spark | lecture (TP4) |
| `sql/` | requêtes SQL sur l'entrepôt (modèle en étoile) | TP3 (les exécuter, en écrire une) |
| `config/` | configuration des services (bases, métriques, alertes, tableaux de bord) | TP5 et projet uniquement |
| `docker/` | recettes des images Docker | non |
| `scripts/` | outils : recette de la plateforme, génération des tableaux de bord | lecture (TP5) |
| `iac/` | code Terraform de la démonstration du jour 3, faite par le formateur (un tableau de bord Grafana décrit en code) | lecture seule |
| `data/` | **le lac de données local**, rempli par les pipelines (bronze, silver, gold) | jamais à la main |
| `logs/` | journaux d'Airflow | pour déboguer |
| `ml/` | **tout le module 2** (voir section 5) | oui, au module 2 |
| `docker-compose.yml` | la plateforme du module 1 | non |
| `docker-compose.ml.yml` | les services ajoutés pour le module 2 | non |
| `.env` / `.env.light` | versions, taille du cluster Spark (standard / allégé), ports du poste | seulement pour changer un port |

### Les distinctions qui prêtent à confusion

**`dags/` ou `jobs/` ?** Un DAG Airflow **orchestre** : il décrit des tâches, leurs dépendances, leurs
relances, leur planning. Il ne doit pas faire de calcul lourd. Un job Spark (`jobs/`) **calcule** : il est
envoyé par Airflow (`SparkSubmitOperator`) au cluster Spark, qui le répartit sur ses executors. Airflow dit
*quand*, Spark dit *comment calculer*.

**`dags/shopflow_pipeline.py` ou `dags/shopflow_lib/` ?** Le fichier du DAG ne contient que l'enchaînement.
Le code réel (appeler l'API, contrôler la qualité, charger l'entrepôt) est dans `shopflow_lib/` : on peut
donc le tester sans Airflow (`python -m shopflow_lib.extract customers`).

**`data/` sur votre poste ou `/opt/data` dans les commandes ?** C'est **le même dossier**, vu de deux
endroits. Les conteneurs le voient sous `/opt/data`, votre explorateur de fichiers sous `data/`. De même :
`dags/` = `/opt/airflow/dags`, `jobs/` = `/opt/jobs`, `scripts/` = `/opt/scripts`, `ml/` = `/workspace/ml`.
Les chemins qui commencent par `/opt` ou `/workspace` s'utilisent **dans** un conteneur.

**`data/` est jetable.** Tout ce qu'il contient est produit par les pipelines et peut être régénéré.
Ne le versionnez pas, ne le modifiez pas à la main.

| Sous-dossier de `data/` | Contenu | Produit par |
|---|---|---|
| `bronze/` | données brutes, telles que reçues (JSON de l'API, Parquet de PostgreSQL, CSV de commandes) | TP1, `shopflow_00_generate_orders` |
| `silver/` | données nettoyées, conformes, pseudonymisées | TP2, pipeline |
| `gold/` | tables prêtes pour l'usage : agrégats et modèle en étoile (`fact_sales`, `dim_*`) | job Spark |
| `reports/` | rapports qualité (JSON) | TP2 |
| `spark-events/` | historique des jobs Spark (lu par le History Server) | Spark |
| `fe/` | données du module 2 (générées au premier lancement d'un notebook) | module 2 |

**Base `shop` ou base `dwh` ?** Dans PostgreSQL, `shop` est la **source** (le catalogue produits du site),
`dwh` est l'**entrepôt** que vous alimentez. Vous lisez l'une, vous écrivez dans l'autre.

---

## 3. Le module 1 (Data engineering), TP par TP

| TP | Quand | Ce que vous faites | Fichiers | Où voir le résultat |
|---|---|---|---|---|
| **TP0** installation | J1 matin, 30 min | démarrer la plateforme, compléter le tableau des conteneurs, générer les commandes | `tp/TP0_installation.md` ; DAG `shopflow_00_generate_orders` | Airflow, Spark Master, Prometheus |
| **TP1** collecte | J1 matin | appeler une API capricieuse (relances, jeton, pagination), extraire une base en incrémental | **à compléter** : `dags/shopflow_lib/extract.py` | `data/bronze/` |
| **TP2** qualité et RGPD | J1 après-midi | auditer, nettoyer, pseudonymiser, mesurer la k-anonymat, fiche de catalogue | **à compléter** : `dags/shopflow_lib/quality.py` | `data/silver/`, `data/reports/` |
| **TP3** Airflow | J2 matin | lire, exécuter, casser et réparer le pipeline ; interroger l'entrepôt en étoile ; ajouter une tâche | `dags/shopflow_pipeline.py`, `sql/etoile.sql` | Airflow (Graph, Logs), base `dwh` |
| **TP4** Spark et ressources | J2 après-midi | comparer 4 profils de ressources, lire le Spark UI, provoquer une contention | `dags/lab_spark_profiles.py`, `dags/lab_spark_contention.py`, `jobs/transform_orders.py`, `dags/shopflow_lib/spark_conf.py` | History Server, Grafana |
| **TP5** observabilité | J3, guide du projet | requêtes PromQL, tableau de bord, alertes | `config/prometheus/alerts.yml`, `scripts/build_dashboards.py` | Prometheus, Grafana |
| **Projet** | J3, 10h45-15h | un brief au choix, en binôme | `tp/Projet_integre.md` | soutenance à 15h |

Bon à savoir :
* **Le TP3 utilise votre code des TP1 et TP2.** S'il n'est pas terminé, le pipeline échoue : le formateur
  peut fournir une version complète de `shopflow_lib/` au début du jour 2. Gardez une copie de la vôtre.
* **Le TP4 commence par un DAG long** (`lab_spark_profiles`, jusqu'à 40 min selon les postes) : lancez-le dès 13h30, le cours
  se déroule pendant qu'il tourne.
* Après avoir modifié un DAG, Airflow le recharge seul (comptez jusqu'à une minute ; une erreur de syntaxe
  s'affiche en haut de la page des DAG). Après avoir modifié `shopflow_lib/`, relancez simplement la tâche.

---

## 4. Le projet et la soutenance (module 1)
Tout est dans `tp/Projet_integre.md` : les trois briefs, les livrables, le format (7 min par binôme)
et la grille de notation. Le guide `tp/TP5_observabilite.md` liste ce qui sera vérifié en démonstration.

---

## 5. Le module 2 (Feature engineering), dans `ml/`

### Démarrer
```bash
docker compose -f docker-compose.yml -f docker-compose.ml.yml up -d --build \
    postgres seaweedfs mlflow jupyter churn-api jaeger prometheus grafana
```
Spark et Airflow ne sont pas utilisés : ~4 Go de RAM suffisent.

| Interface | Adresse |
|---|---|
| JupyterLab (vous y travaillez) | http://localhost:8888 |
| MLflow (suivi des runs, registry) | http://localhost:5050 |
| API churn | http://localhost:8001/docs |
| Jaeger (traces de l'API) | http://localhost:16686 |
| Grafana | http://localhost:3000 |

### La carte de `ml/`
| Dossier | Rôle | Vous y touchez ? |
|---|---|---|
| `ml/tp/` | **énoncés** FE-0 à FE-5, projet et soutenance | vous les lisez |
| `ml/notebooks/` | **un notebook par TP** : c'est là que vous exécutez et analysez | oui, tout le temps |
| `ml/fe_lib/` | **la bibliothèque du module** : cible, features, encodages, pipeline, sélection, explications | **oui** (`TODO`) |
| `ml/feature_repo/` | définitions du feature store Feast | lecture (FE-2) |
| `ml/serving/` | l'API de prédiction (FastAPI, métriques, traces) | lecture (FE-5) |
| `ml/data/` | embeddings d'avis pré-calculés, fournis par le formateur | non |
| `ml/scripts/` | recette du module, initialisation de MLflow | non |
| `ml/docker/`, `ml/config/` | image Docker et configuration du stockage S3 (SeaweedFS) | non |

**Notebook ou `fe_lib` ?** Le notebook **utilise** les fonctions, `fe_lib/` les **définit**. Vous écrivez le
code dans `fe_lib/*.py` (depuis JupyterLab : ouvrez le fichier dans l'explorateur de gauche), puis vous
relancez la cellule du notebook : `%autoreload` recharge votre code sans redémarrer le noyau. Pourquoi
cette séparation ? Le même code sert à l'entraînement, au feature store et à l'API : une feature calculée
différemment en production qu'à l'entraînement est l'une des premières causes de modèles qui se dégradent.

**MLflow garde la trace de tout.** Chaque run (paramètres, métriques, figures, modèle) apparaît sur
http://localhost:5050, expérience `shopflow-churn`. Le livrable de la soutenance est un run MLflow.

### TP par TP
| TP | Quand | Notebook | À compléter dans `ml/fe_lib/` | Résultat |
|---|---|---|---|---|
| **FE-0** installation | J1, 9h | aucun | rien | interfaces ouvertes |
| **FE-1** cible et features | J1 matin | `01_cible_curating_features` | `labels.py`, `features.py` | table d'entraînement, runs MLflow |
| **FE-2** cardinalité, texte, pipeline, Feast | J1 après-midi | `02_cardinalite_texte_pipeline_feast` | `encoding.py`, `pipeline.py` | 9 runs comparés, feature store |
| **FE-3** sélection | J2 matin | `03_selection_features` | `selection.py` | liste de features justifiée |
| **FE-4** explicabilité et équité | J2 matin | `04_explicabilite_shap_lime` | `explain.py` | rapport d'explicabilité |
| **FE-5** registry, serving, traces | J2, 13h30 (démo) | `05_registry_serving` | rien | modèle servi, visible dans Grafana et Jaeger |
| **Soutenance** | J2, 15h30 | | | voir `ml/tp/FE_Projet_soutenance.md` |

Les notebooks s'enchaînent : FE-2 réutilise la table construite en FE-1, etc. Exécutez-les dans l'ordre.
Si une fonction `TODO` n'est pas terminée, le notebook suivant échoue : le formateur fournit la version complète
du fichier concerné au début de la demi-journée suivante. Gardez une copie de la vôtre.

---

## 6. Dépannage
| Symptôme | Que faire |
|---|---|
| `port is already allocated` / `address already in use` | port occupé sur le poste : `docs/CONNEXION_BDD_ET_PORTS.md`, section 4 |
| `pull access denied for de-lab/...` | `docker compose build`, puis `docker compose pull --ignore-buildable` |
| `can't open file '.../C:/Program Files/Git/...'` | Git Bash : utilisez la forme `bash -c "..."` ou PowerShell (section 1) |
| `NameResolutionError ... mock-api` ou `No module named ...` | la commande a été lancée sur votre poste au lieu du conteneur : `docker compose exec airflow bash -c "..."` |
| Un service redémarre en boucle | `docker compose logs <service>` ; souvent un manque de RAM : mode allégé |
| Job Spark bloqué en « WAITING » | un autre job occupe les cœurs : attendez sa fin ou arrêtez-le dans le Spark Master |
| Permission denied sur `data/` (Linux) | `chmod -R 777 data logs` |
| `NotImplementedError` | une fonction `TODO` n'est pas encore écrite : c'est votre travail |
| Notebook : ma modification de `fe_lib` n'est pas prise en compte | réexécutez la cellule ; sinon *Kernel > Restart* puis exécutez depuis le début |
| API churn : 503 « aucun modèle » | aucun modèle promu : terminez la section registry du notebook 05 puis `POST /reload` |
| Tout remettre à zéro (module 1) | `docker compose down -v`, puis videz `data/` et `logs/` |
