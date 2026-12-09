# TP 1 : Collecte multi-sources robuste (J1 matin, 2 h)

Compétence visée : **C1.7** (agréger différentes sources de données).
Fichier à compléter : `dags/shopflow_lib/extract.py` (blocs `TODO`).

## Contexte
ShopFlow reçoit ses données de trois sources aux contraintes différentes :

| Source | Accès | Contraintes |
|---|---|---|
| CRM clients | API REST `http://mock-api:8000` | OAuth2, pagination, **429** (rate limit), **500** aléatoires |
| Catalogue produits | PostgreSQL `shop.products` | extraction **incrémentale** sur `updated_at` |
| Commandes | fichiers CSV déposés dans `data/bronze/orders` | volumétrie (millions de lignes), dépôt asynchrone |

## Partie A : l'API (1 h)
1. Explorez l'API :
   ```bash
   curl -s localhost:8000/health
   TOKEN=$(curl -s -X POST localhost:8000/oauth/token \
     -d grant_type=client_credentials -d client_id=shopflow -d client_secret=s3cr3t-en-variable \
     | python3 -c "import sys,json;print(json.load(sys.stdin)['access_token'])")
   curl -s -H "Authorization: Bearer $TOKEN" "localhost:8000/customers?page=1&page_size=2"
   ```
   Sous Windows **PowerShell** (même chose, sans `python3` sur le poste) :
   ```powershell
   curl.exe -s localhost:8000/health
   $TOKEN = (Invoke-RestMethod -Method Post -Uri http://localhost:8000/oauth/token `
     -Body @{grant_type="client_credentials"; client_id="shopflow"; client_secret="s3cr3t-en-variable"}).access_token
   curl.exe -s -H "Authorization: Bearer $TOKEN" "localhost:8000/customers?page=1&page_size=2"
   ```
   Relancez la dernière commande 10 fois. Que constatez-vous ?
2. Implémentez `get_with_retry` :
   - 200 → renvoyer le JSON
   - 401 → rafraîchir le jeton (une fois) et réessayer
   - 429 → attendre la durée indiquée par `Retry-After`
   - 5xx → **backoff exponentiel avec jitter** (0,5 s, 1 s, 2 s… plafonné à 30 s)
   - autre 4xx → lever une exception immédiatement (inutile d'insister)
   - incrémenter les compteurs de `ApiStats`
3. Implémentez la boucle de pagination de `fetch_customers` (suivre `next` jusqu'à `None`).
4. Lancez :
   ```bash
   docker compose exec airflow bash -c "cd /opt/airflow/dags && python -m shopflow_lib.extract customers"
   ```
   Notez le nombre de lignes, d'appels et de relances. **Combien de clients attendiez-vous ?** (indice : `/health`)

## Partie B : la base de données (40 min)
1. Connectez-vous : `docker compose exec postgres psql -U shop -d shop` puis explorez `products`.
2. Implémentez `extract_products(engine, watermark)` :
   - sans watermark → *full load* ; avec watermark → seulement `updated_at > watermark`
   - **requête paramétrée obligatoire** (`sqlalchemy.text` + `params`)
3. Testez le full load (`python -m shopflow_lib.extract products`).
4. Simulez des modifications côté source : `SELECT shop_simulate_updates(20);`
   Écrivez un petit test qui appelle `extract_products` avec le watermark du premier passage :
   combien de lignes ressortent ?

## Partie C : réflexion (20 min)
1. Pourquoi `save_json` écrit-il d'abord un fichier `.tmp` avant de le renommer ?
2. Full load ou incrémental : avantages et risques de chaque approche ? Que se passe-t-il
   si une ligne est **supprimée** dans la source ?
3. Où **ne faut-il pas** écrire `client_secret` ? Où faut-il le stocker ?
4. Démonstration formateur : Apache NiFi. Dans quel cas l'utiliser plutôt qu'un script Python ?

## Livrable
`extract.py` complété + tableau : source, volume collecté, durée, nombre de relances.
