# Fiche catalogue : `silver/customers`

| Rubrique | Valeur |
|---|---|
| **Nom** | `silver.customers` (`/opt/data/silver/customers.parquet`) |
| **Description** | Référentiel clients ShopFlow nettoyé, dédoublonné et pseudonymisé, pour l'analytique et l'entrepôt (`dim_customer`). |
| **Source** | API CRM (`GET /customers`, OAuth2) → bronze `bronze/customers/dt=AAAA-MM-JJ/customers.json` |
| **Producteur** | DAG Airflow `shopflow_pipeline`, tâche `quality_customers` (`shopflow_lib.quality`) |
| **Propriétaire (data owner)** | Direction relation client (CRM) |
| **Responsable technique (data steward)** | Équipe data engineering ShopFlow |
| **Fréquence** | Quotidienne (exécution planifiée du DAG), rechargement complet |
| **Volume** | ~20 000 lignes (1 ligne par client) |
| **Clé** | `customer_id` (unique, non nul, format `C\d{6}`) |
| **Qualité** | Rapport `reports/quality_customers_bronze_<date>.json`. Bloquant : `customer_id` nul. Seuils `mostly` 0,97–0,98 sur les attributs corrigeables. |

## Colonnes

| Colonne | Type | Classe RGPD | Traitement | Description |
|---|---|---|---|---|
| `customer_id` | string | Identifiant (pseudonyme interne) | conservé | Clé technique, jointure avec les commandes |
| `email_hash` | string | Pseudonyme | SHA-256 salé de l'email normalisé | Jointures inter-sources sans email en clair |
| `country` | string | Quasi-identifiant | normalisé (référentiel ISO FR/BE/CH/DE/ES/IT/LU) | Pays de résidence |
| `age_band` | string | Quasi-identifiant | généralisé (`<18`, `18-24` … `65+`, `inconnu`) | Tranche d'âge calculée à la date du traitement |
| `signup_month` | string `AAAA-MM` | Quasi-identifiant | généralisé | Mois d'inscription |
| `consent_marketing` | bool | Donnée personnelle (préférence) | conservé | Consentement aux usages marketing |
| `updated_at` | timestamp | Technique | conservé | Dernière modification dans le CRM |

Supprimés (minimisation) : `first_name`, `last_name`, `email`, `phone`, `city`, `birth_date`, `signup_date`.

## Conformité

| Rubrique | Valeur |
|---|---|
| **Statut RGPD** | Données **pseudonymisées**, donc toujours personnelles (considérant 26 du RGPD) |
| **Bases légales** | Exécution du contrat (art. 6.1.b) pour le suivi des ventes ; intérêt légitime (art. 6.1.f) pour l'analytique agrégée ; **consentement** (art. 6.1.a) pour tout usage marketing ou recommandation, limité aux lignes `consent_marketing = true` |
| **Conservation** | Durée de la relation commerciale + 3 ans après le dernier contact (recommandation CNIL), puis suppression ou anonymisation |
| **Accès** | Lecture : équipes data et BI (rôle `analyst`). Écriture : compte de service Airflow uniquement. Le **sel** est stocké dans la Variable Airflow `pseudo_salt` (idéalement un secrets backend), accessible au seul compte de service. |
| **Partage externe** | Interdit en l'état. Utiliser `anonymize_for_sharing` (sans `customer_id` ni `email_hash`, `signup_month` généralisé en année, k ≥ 5), après validation du DPO. |
| **Contacts** | DPO : validation des traitements et des partages. RSSI : contrôle des accès, gestion du sel et des secrets. |
