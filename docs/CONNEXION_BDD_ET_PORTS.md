# Connexion aux bases de données et gestion des ports

Ce document répond à trois questions :
1. **Comment se connecter** aux bases PostgreSQL du lab (depuis un conteneur, depuis votre poste, depuis un outil graphique) ?
2. **Un port est déjà utilisé** sur mon poste (typiquement 5432) : comment le savoir et quoi faire ?
3. **Comment changer** le port d'un service sans rien casser ?

---

## 1. Le principe à comprendre : port du poste et port du conteneur

Chaque service tourne dans un conteneur et écoute sur **son** port (PostgreSQL : 5432). Docker « publie »
ce port sur votre poste avec une ligne de la forme `poste:conteneur` :

```
ports: ["${PG_PORT:-5432}:5432"]
          │                 └─ port DANS le conteneur : ne change jamais
          └─ port sur VOTRE POSTE : 5432 par défaut, modifiable par la variable PG_PORT
```

Conséquence essentielle :

| Qui se connecte ? | Adresse à utiliser | Change si vous modifiez PG_PORT ? |
|---|---|---|
| Un autre conteneur (Airflow, Spark, MLflow, Jupyter...) | `postgres:5432` | **non** |
| Vous, depuis votre poste (psql, DBeaver, pgAdmin, VS Code, Python local) | `localhost:<PG_PORT>` | oui |

Changer un port publié ne touche donc **ni le code des TP, ni les DAG, ni les connexions Airflow** :
ils utilisent tous le nom du service (`postgres`) et le port interne (5432).

> Piège fréquent : dans un conteneur, `localhost` désigne **le conteneur lui-même**, pas votre poste ni
> PostgreSQL. Dans le code qui tourne dans Docker, écrivez toujours `postgres`, jamais `localhost`.

---

## 2. Les bases et les comptes

Un seul serveur PostgreSQL, plusieurs bases. Comptes de laboratoire (jamais en production) :

| Base | Utilisateur / mot de passe | Contenu | Module |
|---|---|---|---|
| `shop` | `shop` / `shop` | **source** : catalogue produits du site ShopFlow (à lire) | Data engineering |
| `dwh` | `dwh` / `dwh` | **entrepôt** : tables gold et modèle en étoile (`fact_sales`, `dim_*`) | Data engineering |
| `airflow` | `airflow` / `airflow` | métadonnées d'Airflow : **ne pas modifier** | Data engineering |
| `mlflow` | `mlflow` / `mlflow` | métadonnées de MLflow (créée par le module 2) : **ne pas modifier** | Feature engineering |
| (toutes) | `postgres` / `postgres` | super-utilisateur | formateur |

Les comptes sont créés au **premier** démarrage du volume PostgreSQL (`config/postgres/init.sql`).
Modifier ce fichier ensuite n'a aucun effet tant que le volume existe (voir section 6).

---

## 3. Se connecter

### 3.1 Sans rien installer : psql dans le conteneur (recommandé)
Aucun port du poste n'est utilisé : ça marche même si 5432 est occupé.
```bash
docker compose exec postgres psql -U dwh -d dwh
```
Commandes utiles dans psql : `\dt` (tables), `\d fact_sales` (structure), `\q` (quitter).

Exécuter un fichier SQL du dépôt :
```bash
docker compose exec -T postgres psql -U dwh -d dwh < sql/etoile.sql                      # bash, Git Bash, macOS, Linux
Get-Content sql/etoile.sql | docker compose exec -T postgres psql -U dwh -d dwh          # PowerShell
```

### 3.2 Le plus simple pour visualiser : pgAdmin du lab
Ouvrez **http://localhost:5480** : pas d'écran de connexion, et les serveurs sont déjà déclarés dans le
groupe *DE-LAB* (`dwh`, `shop`, `mlflow`) avec leurs mots de passe. Dépliez *dwh > Databases > dwh >
Schemas > public > Tables*, clic droit sur une table > *View/Edit Data*, ou *Tools > Query Tool* pour
écrire du SQL (ouvrez-y `sql/etoile.sql`).

* pgAdmin tourne **dans** Docker : il se connecte à `postgres:5432`, même si vous avez changé `PG_PORT`.
* Il démarre avec la plateforme en mode standard (`COMPOSE_PROFILES=pgadmin` dans `.env`). En mode allégé,
  il est désactivé pour économiser la mémoire (~200 Mo) ; pour le lancer quand même :
  `docker compose --env-file .env.light --profile pgadmin up -d pgadmin`.
* Ne modifiez pas les bases `airflow` et `mlflow` : ce sont les métadonnées des outils.
* Le serveur `mlflow` n'est joignable qu'une fois le module 2 démarré (base créée par MLflow).

### 3.3 Depuis votre poste : psql installé localement
```bash
psql -h localhost -p 5432 -U dwh -d dwh          # remplacez 5432 par votre PG_PORT
```
Si `psql` répond `password authentication failed for user "dwh"` alors que le mot de passe est bon,
vous parlez probablement à **un autre PostgreSQL** installé sur votre poste : voir section 4.

### 3.4 Votre propre outil graphique (DBeaver, pgAdmin installé, DataGrip, extension VS Code)
| Champ | Valeur |
|---|---|
| Hôte | `localhost` (ou `127.0.0.1`) |
| Port | `5432`, ou la valeur de `PG_PORT` |
| Base | `dwh` (ou `shop`) |
| Utilisateur / mot de passe | `dwh` / `dwh` (ou `shop` / `shop`) |
| SSL | désactivé |

Un outil qui tourne **dans un conteneur** (comme le pgAdmin du lab) est « un autre conteneur » : il utilise
`postgres` et `5432`.

### 3.5 Depuis du code Python
```python
from sqlalchemy import create_engine, text

# Code qui tourne DANS un conteneur du lab (DAG Airflow, notebook Jupyter) :
engine = create_engine("postgresql+psycopg2://dwh:dwh@postgres:5432/dwh")

# Script lancé sur VOTRE POSTE :
engine = create_engine("postgresql+psycopg2://dwh:dwh@localhost:5432/dwh")   # port = PG_PORT

with engine.connect() as c:
    print(c.execute(text("select count(*) from fact_sales")).scalar())
```
Dans les DAG, utilisez les connexions Airflow déjà déclarées (`PostgresHook(postgres_conn_id="dwh")`)
plutôt qu'une URL écrite en dur.

---

## 4. Le port 5432 (ou un autre) est déjà utilisé

### 4.1 Les symptômes
Au `docker compose up`, PostgreSQL ne démarre pas et Docker affiche l'un de ces messages :
* `Bind for 0.0.0.0:5432 failed: port is already allocated` (souvent un autre conteneur) ;
* `ports are not available: exposing port TCP 0.0.0.0:5432 ...` (Windows) ;
* `address already in use` (macOS, Linux).

Cas plus sournois : le conteneur démarre, mais vos outils du poste se connectent à un **autre**
PostgreSQL (erreur d'authentification, base `dwh` introuvable).

### 4.2 Trouver qui occupe le port
| Système | Commande |
|---|---|
| Windows (PowerShell) | `Get-NetTCPConnection -LocalPort 5432 -State Listen` puis `Get-Process -Id <OwningProcess>` |
| Windows (cmd) | `netstat -ano \| findstr :5432` puis `tasklist /FI "PID eq <PID>"` |
| macOS | `lsof -nP -iTCP:5432 -sTCP:LISTEN` |
| Linux | `sudo ss -ltnp \| grep 5432` |
| Un autre conteneur ? | `docker ps --format "table {{.Names}}\t{{.Ports}}" \| grep 5432` |

Coupables habituels pour 5432 : un PostgreSQL installé sur le poste (service Windows
`postgresql-x64-NN`, Postgres.app, Homebrew), ou le conteneur PostgreSQL d'un autre projet.

### 4.3 Deux solutions

**Solution A : changer le port du lab (recommandée, rien à désinstaller).**
Dans `.env` (et dans `.env.light` si vous utilisez le mode allégé), décommentez et modifiez :
```
PG_PORT=5433
```
Puis recréez le service : `docker compose up -d postgres`. Désormais, **depuis votre poste**, la base est
sur `localhost:5433`. Les conteneurs, eux, continuent d'utiliser `postgres:5432` : rien d'autre à changer.

**Solution B : libérer le port** (si vous n'avez pas besoin de l'autre service pendant le cours).
| Origine | Arrêt temporaire |
|---|---|
| Service Windows | PowerShell en administrateur : `Get-Service *postgres*` puis `Stop-Service <nom>` |
| Homebrew (macOS) | `brew services stop postgresql@16` (adaptez la version) |
| Postgres.app (macOS) | menu de l'application > *Stop* |
| Linux | `sudo systemctl stop postgresql` |
| Autre conteneur | `docker stop <nom_du_conteneur>` |

### 4.4 Windows : ports « réservés » par le système
Sous Windows, Hyper-V/WSL réserve parfois des plages de ports : le port paraît libre (aucun processus)
mais Docker refuse de l'utiliser (`access permissions`). Pour voir les plages réservées :
```powershell
netsh interface ipv4 show excludedportrange protocol=tcp
```
Si votre port tombe dans une plage, choisissez-en un autre en dehors (solution A).

---

## 5. Changer n'importe quel port

Tous les ports publiés sont réglables de la même façon. Valeurs par défaut :

| Service | Variable | Défaut | Adresse sur le poste |
|---|---|---|---|
| PostgreSQL | `PG_PORT` | 5432 | `localhost:5432` |
| Airflow | `AIRFLOW_PORT` | 8080 | http://localhost:8080 |
| API CRM simulée | `MOCK_API_PORT` | 8000 | http://localhost:8000 |
| Spark Master (UI) | `SPARK_MASTER_UI_PORT` | 8088 | http://localhost:8088 |
| Spark Worker (UI) | `SPARK_WORKER_UI_PORT` | 8089 | http://localhost:8089 |
| Spark UI du driver (1er / 2e job) | `SPARK_UI_PORT` / `SPARK_UI_PORT_2` | 4040 / 4041 | http://localhost:4040 |
| Spark History Server | `SPARK_HISTORY_PORT` | 18080 | http://localhost:18080 |
| Prometheus | `PROMETHEUS_PORT` | 9090 | http://localhost:9090 |
| Pushgateway | `PUSHGATEWAY_PORT` | 9091 | http://localhost:9091 |
| statsd-exporter (métriques Airflow) | `STATSD_EXPORTER_PORT` | 9102 | http://localhost:9102/metrics |
| cAdvisor | `CADVISOR_PORT` | 8090 | http://localhost:8090 |
| pgAdmin | `PGADMIN_PORT` | 5480 | http://localhost:5480 |
| Grafana | `GRAFANA_PORT` | 3000 | http://localhost:3000 |
| *Module Feature engineering* | | | |
| MLflow | `MLFLOW_PORT` | 5050 | http://localhost:5050 |
| JupyterLab | `JUPYTER_PORT` | 8888 | http://localhost:8888 |
| API churn | `CHURN_API_PORT` | 8001 | http://localhost:8001/docs |
| Jaeger | `JAEGER_UI_PORT` | 16686 | http://localhost:16686 |
| SeaweedFS (S3 / UI) | `SEAWEED_S3_PORT` / `SEAWEED_UI_PORT` | 8333 / 9333 | http://localhost:9333 |

Trois façons de fixer une valeur, par ordre de préférence :
1. **Dans `.env`** (et `.env.light` en mode allégé) : la valeur est retenue pour toutes les commandes.
   Attention : avec `--env-file .env.light`, le fichier `.env` n'est **pas** lu.
2. **Pour une seule commande** :
   `PG_PORT=5433 docker compose up -d` (bash) · `$env:PG_PORT=5433; docker compose up -d` (PowerShell).
3. Libérer le port occupé (section 4.3, solution B).

Après un changement : `docker compose up -d` recrée seulement les services concernés. Vérifiez :
```bash
docker compose port postgres 5432      # affiche 0.0.0.0:5433 si PG_PORT=5433
```
Puis utilisez la nouvelle adresse **dans votre navigateur ou votre outil uniquement** : les adresses
`localhost:...` des énoncés supposent les valeurs par défaut.

---

## 6. Dépannage

| Symptôme | Cause probable | Que faire |
|---|---|---|
| `port is already allocated` / `address already in use` | port pris sur le poste | section 4 |
| Authentification refusée pour `dwh` depuis le poste | vous atteignez un autre PostgreSQL | section 4.2, puis `PG_PORT` |
| `relation "fact_sales" does not exist` | pipeline pas encore exécuté jusqu'à `load_dwh` | lancer `shopflow_pipeline` (TP3) |
| `database "mlflow" does not exist` | module 2 pas encore initialisé | démarrer `docker-compose.ml.yml` (le service MLflow l'initialise) |
| Un compte de `init.sql` n'existe pas | volume PostgreSQL créé avant la modification | `docker compose down -v` puis `up` (**efface toutes les données**) |
| Connexion refusée depuis un DAG ou un notebook | `localhost` utilisé dans un conteneur | écrire `postgres:5432` |
| pgAdmin : http://localhost:5480 ne répond pas | mode allégé, ou profil désactivé | `docker compose --profile pgadmin up -d pgadmin` |
| pgAdmin demande un mot de passe | serveur ajouté à la main, ou base pas encore créée | utilisez les serveurs du groupe DE-LAB ; mot de passe = nom du compte |
| Interface web injoignable après un changement de port | ancienne adresse dans le navigateur | `docker compose port <service> <port_interne>` |
