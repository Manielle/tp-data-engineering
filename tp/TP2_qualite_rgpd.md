# TP 2 : Qualité des données & conformité RGPD (J1 après-midi, 2 h 30)

Compétences visées : **C1.7** (respect du RGPD), **C1.8** (anomalies, valeurs manquantes).
Fichier à compléter : `dags/shopflow_lib/quality.py`.

## Partie A : audit (45 min)
Le mini-framework `Suite` reprend le vocabulaire de Great Expectations :

| `Suite` (kit) | Great Expectations |
|---|---|
| `expect_not_null(col, mostly)` | `ExpectColumnValuesToNotBeNull` |
| `expect_unique(col)` | `ExpectColumnValuesToBeUnique` |
| `expect_match_regex(col, pattern)` | `ExpectColumnValuesToMatchRegex` |
| `expect_in_set(col, values)` | `ExpectColumnValuesToBeInSet` |
| `expect_between(col, low, high)` | `ExpectColumnValuesToBeBetween` |

1. Pour chaque **dimension de la qualité** (complétude, unicité, validité, exactitude,
   cohérence, fraîcheur), proposez au moins une expectation applicable aux clients.
2. Implémentez `audit_customers` et exécutez :
   `docker compose exec airflow bash -c "cd /opt/airflow/dags && python -m shopflow_lib.quality <date>"`
3. Analysez le rapport : quelles anomalies ? Quel pourcentage ? **Lesquelles sont bloquantes ?**
   Justifiez le choix des seuils `mostly`.

## Partie B : correction (30 min)
Implémentez `clean_customers` : dédoublonnage (garder la version la plus récente),
normalisation des pays, emails invalides et dates impossibles ou futures passées à NULL.
Relancez l'audit **sur les données nettoyées** : tous les contrôles passent-ils ?

## Partie C : RGPD (1 h)
1. Classez chaque colonne client : *identifiant direct*, *quasi-identifiant*, *donnée non personnelle*.
2. Pour chaque colonne, choisissez un traitement : **supprimer** (minimisation),
   **pseudonymiser** (hash salé) ou **généraliser** (tranche d'âge, mois).
3. Implémentez `pseudonymize_customers`, puis vérifiez avec `check_no_pii`.
4. **Anonymiser pour partager (15 min).** Le service marketing veut transmettre un extrait clients
   à une agence externe. Le hash de l'email ne suffit pas : c'est encore une donnée personnelle.
   - Implémentez `k_anonymity(df, quasi_ids, k=5)` et mesurez-la sur `["country", "age_band"]`,
     puis sur `["country", "age_band", "signup_month"]`. Quelle combinaison isole des clients ?
   - Généralisez `signup_month` en année et mesurez à nouveau.
   - Implémentez `anonymize_for_sharing` (sans `customer_id` ni `email_hash`, classes de moins de
     k lignes supprimées). Combien de lignes perdez-vous ? Quel compromis utilité / risque ?
5. Questions :
   - Pourquoi **saler** le hash de l'email ? Où le sel est-il stocké ?
   - Une donnée pseudonymisée est-elle encore une donnée personnelle ? Et une donnée anonymisée ?
   - `consent_marketing = False` : qu'est-ce que cela change pour un modèle de recommandation ?
   - Qui sont le DPO et le RSSI, et à quel moment du projet les impliquer ?
6. Rédigez une **fiche de catalogue** (data catalog minimaliste) pour le jeu silver `customers` :
   source, propriétaire, fréquence, colonnes, base légale, durée de conservation, accès.

## Livrable
Rapport qualité JSON + `quality.py` complété (dont k-anonymat) + fiche de catalogue.
