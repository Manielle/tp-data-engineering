# TP FE-1 : Du besoin métier à la cible, et des features sans fuite (J1, 10h-12h30)

Notebook : `01_cible_curating_features.ipynb` · Code à compléter : `fe_lib/features.py`, `fe_lib/labels.py`

## Objectifs
- Formaliser un problème IA avant de toucher aux données : population, date de décision, cible, horizon
- Curating des données d'entraînement : doublons, censure, colonnes mesurées « trop tard », découpage temporel
- Créer des features temporelles (fenêtres, lags, tendances), calendaires, d'interaction et métier
- Tracer jeux de données et résultats dans MLflow

## Étapes
1. **Définition du problème** (15 min) : rédigez en 3 lignes population / date de décision / cible.
2. **Curating** (20 min) : doublons de commandes, colonnes mesurées à l'extraction, snapshots et censure.
3. **Features** (1 h 15) : complétez `order_features` (dont la récence en **jours ouvrés**, `np.busday_count`)
   et `add_derived`, ajoutez une feature métier.
4. **Fuites** (30 min) : `leakage_report`, puis comparaison MLflow des runs `baseline_logreg` et `AVEC_FUITE_crm`.

## Livrable
`features.py` complété, définition du problème, capture de la comparaison des deux runs MLflow.
