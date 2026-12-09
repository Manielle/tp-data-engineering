# Projet intégré ShopFlow : brief C, pilotage FinOps

Objectif : réduire le coût du pipeline de 30 % sans dégrader la qualité.

## Architecture

```
API CRM (clients)        -> extract_customers -> quality_customers -+
PostgreSQL (produits)    -> extract_products  -> quality_products  -+-> spark_transform -> load_dwh -> notify_success
Fichiers CSV (commandes) -> wait_for_orders (sensor) ---------------+                              -> finops_metrics
```

- Collecte : API (OAuth2, pagination, relances sur 429/500), PostgreSQL en incrémental, fichiers CSV.
- Qualité : contrôles automatiques, seuil bloquant si `customer_id` absent ou moins de 1 000 lignes.
- RGPD : minimisation, pseudonymisation de l'email, tranche d'âge, contrôle `check_no_pii`.
- Spark : nettoyage, jointures, écriture de la gold en étoile.
- Airflow : relances avec délai croissant, timeouts, pool `spark_pool`, chargement idempotent.
- Observabilité : 2 métriques métier, tableau de bord Grafana pour la DSI, 1 alerte de budget.

## Grain et modèle de la table

Le brief C mesure le coût du job qui construit le modèle en étoile : `fact_sales` et 4 dimensions
(`dim_date`, `dim_customer`, `dim_product`, `dim_channel`). Le grain de `fact_sales` est une ligne par
commande (2 957 909 lignes).

## Choix

- Coût mesuré en cœurs-secondes : durée du job Spark × cœurs réservés.
- Profil Spark `equilibre` (2 executors de 1 cœur et 768 Mo, 8 partitions, AQE) : dans le TP 4, il
  coûte 504 cœurs-secondes contre 984 pour `sous_dimensionne` et 5 323 pour `trop_de_partitions`.
- Optimisation : cache du DataFrame enrichi, réutilisé par plusieurs écritures. Sans cache, Spark le
  recalcule à chaque fois.
- Alerte : un run au-dessus de 580 cœurs-secondes. Elle ne réveille personne la nuit, une dérive de
  coût se traite le jour ouvré suivant.

| Variante | Runs mesurés (cœurs-secondes) | Moyenne |
|---|---|---|
| avant (sans cache) | 729,4 ; 826,9 ; 879,7 | 812,0 |
| après (avec cache) | 483,3 ; 445,2 ; 510,6 ; 463,5 ; 541,7 | 488,9 |

Le coût baisse de 40 % en moyenne. La qualité est inchangée : même nombre de lignes dans `fact_sales`
et mêmes résultats des contrôles qualité clients.

## Limites

- 3 et 5 runs par variante seulement, sur un poste dont la mémoire libre varie.
- Mesures faites en mode allégé (1 worker de 2 cœurs et 2 Go).
- Le coût ne compte que le calcul Spark, pas le stockage ni le réseau.

## En production

- Suivre le coût réellement facturé par le cloud.
- Ajouter l'autoscaling et l'arrêt automatique du cluster.
- Remplacer le full refresh par un chargement incrémental par partition.
- Stocker les secrets dans un secrets backend.
