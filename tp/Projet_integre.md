# Projet intégré et soutenance : évaluation du module (J3)

Par **binômes** (un trinôme si l'effectif est impair). Chaque binôme choisit un **brief** et
étend le pipeline ShopFlow construit pendant les TP. L'évaluation du module se fait
**par soutenance**, l'après-midi du jour 3.

## Planning du jour 3

| Heure | Activité |
|---|---|
| 9h00 - 10h30 | Cours observabilité (Prometheus, Grafana, alertes) + démonstration |
| 10h30 - 10h45 | Lancement : briefs, attendus, format de soutenance, ordre de passage |
| 10h45 - 12h30 | Projet en autonomie (le formateur passe dans chaque binôme) |
| 13h30 - 15h00 | Projet : finalisation et préparation de la démo |
| **15h00 - 17h00** | **Soutenances** (7 min par binôme, enchaînées) |

Capacité : 120 min ÷ 7 min = **15 binômes** (30 étudiants) sans marge, 13 avec 10 min de marge.
Au-delà : soutenances de 6 min (5 min de démo + 1 question individuelle par personne) ou
démarrage à 14h30.

## Briefs

**Brief A : Recommandation produit.** Le data scientist veut une table `gold.customer_product_affinity`
(client × catégorie : nb d'achats, montant, récence) mise à jour chaque jour, sans aucune
donnée personnelle directe. Contrainte : exclure les clients sans consentement marketing.

**Brief B : Détection de fraude.** Produire chaque jour `gold.payment_anomalies` : commandes
dont le montant dépasse de 3 écarts-types la moyenne du client, ou remboursées moins de 24 h
après paiement. Contrainte : SLA de fraîcheur de 2 h, avec une alerte si dépassé.

**Brief C : Pilotage FinOps.** La DSI veut réduire le coût du pipeline de 30 %. Mesurer
le coût actuel (cœurs × secondes), proposer et démontrer une configuration optimisée
(ressources Spark, partitions, cache, fréquence), sans dégrader la qualité.

**Pour les trois briefs**, la table produite s'appuie sur le modèle en étoile de la gold
(`fact_sales` et ses dimensions, voir `sql/etoile.sql`) plutôt que de relire le silver : A part de
`fact_sales` × `dim_customer` (consentement) × `dim_product` (catégorie), B de `fact_sales` × `dim_date`,
C mesure le coût du job qui construit l'étoile. Indiquez le grain de votre table dans le README de votre projet.

## Livrables attendus (montrés pendant la démo)
1. **Collecte** depuis au moins deux sources, avec gestion d'erreurs et logs
2. **Contrôles qualité** automatisés, avec un seuil bloquant justifié
3. **Conformité RGPD** : minimisation et pseudonymisation, contrôle `check_no_pii`
4. **Job Spark** dimensionné et justifié (s'appuyer sur la recommandation du TP 4)
5. **DAG Airflow** orchestrant l'ensemble (retries, idempotence, pool)
6. **Observabilité** (guide TP 5) : 2 métriques métier, `promql.md`, 1 tableau de bord, 1 alerte
7. **README de votre projet**, d'une page : architecture, grain et modèle de la table, choix, limites, ce que vous feriez en production

## Déroulé d'une soutenance (7 min)
1. **Démo (4 min)**, binôme : DAG vert dans Airflow, table produite dans `dwh`, tableau de bord
   Grafana, alerte. Pas de slides : on montre la plateforme qui tourne.
2. **Questions individuelles (3 min)** : chaque étudiant répond **seul** à une question tirée par
   le formateur, sur une partie du projet **qu'il n'a pas présentée**. Son binôme ne peut pas répondre
   à sa place.

Avant le début des soutenances, chaque binôme dépose son dossier (DAG, `promql.md`, JSON du tableau
de bord, README) dans l'espace indiqué par le formateur.

## Grille d'évaluation (/20 par étudiant)

**Partie collective : 12 points (même note pour le binôme)**

| Critère | Points |
|---|---|
| Pipeline fonctionnel de bout en bout (DAG vert, données en `dwh`) | 3 |
| Robustesse : retries, gestion d'erreurs, idempotence | 2 |
| Qualité des données et conformité RGPD | 2 |
| Dimensionnement Spark argumenté (mesures à l'appui) | 2 |
| Observabilité : métriques utiles, tableau de bord lisible, alerte justifiée | 2 |
| Clarté de la démo et du README | 1 |

**Partie individuelle : 8 points (note propre à chaque étudiant)**

| Critère | Points |
|---|---|
| Exactitude technique de la réponse | 4 |
| Capacité à justifier un choix (pourquoi ce réglage, cette alerte, ce seuil) | 2 |
| Recul : limites, passage à l'échelle, alternative en production | 2 |

Si la démo ne fonctionne pas en direct (panne réseau, poste), le binôme montre les captures et les
logs du dernier run réussi : la partie collective est plafonnée à 9/12.
