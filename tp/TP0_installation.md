# TP 0 : Prise en main de la plateforme (J1, 30 min)

## Objectifs
- Démarrer la plateforme et identifier le rôle de chaque conteneur
- Situer chaque composant dans le cycle de vie de la donnée

## Étapes
1. `docker compose up -d --build` puis `docker compose ps`.
2. Ouvrez chaque interface (adresses dans le README, section « Les interfaces ») et complétez le tableau :

| Conteneur | Rôle dans l'architecture | Étape du cycle de vie | Port |
|---|---|---|---|
| postgres | | | |
| mock-api | | | |
| spark-master | | | |
| spark-worker | | | |
| spark-history | | | |
| airflow | | | |
| statsd-exporter | | | |
| pushgateway | | | |
| prometheus | | | |
| grafana | | | |

3. Spark Master (http://localhost:8088) : combien de cœurs et de mémoire le cluster offre-t-il ?
   Où ces valeurs sont-elles définies ?
4. Prometheus → *Status > Targets* : quelles cibles sont *UP* et lesquelles sont *DOWN* ? Pourquoi
   les cibles `spark-driver` sont-elles DOWN ?
5. Dans Airflow, activez puis déclenchez **`shopflow_00_generate_orders`** (3 M de lignes par défaut).
   Pendant l'exécution, ouvrez http://localhost:4040 (Spark UI) et regardez le Spark Master :
   une application apparaît en *RUNNING*.
6. Vérifiez le résultat : `ls -lh data/bronze/orders | head`. Combien y a-t-il de fichiers ? Pourquoi ce nombre ?

## À retenir
- Une plateforme data, c'est le **stockage**, le **calcul**, l'**orchestration** et l'**observabilité**.
- Chaque conteneur a un rôle et une capacité limitée : la gestion des ressources commence ici.
