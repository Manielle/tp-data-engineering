# TP FE-4 : Expliquer le modèle pour valider les features (J2, 11h-12h30, dont 30 min de cours)

Notebook : `04_explicabilite_shap_lime.ipynb` · Code : `fe_lib/explain.py`

## Objectifs
- SHAP global (bar, beeswarm) et local (waterfall) ; TreeExplainer vs LinearExplainer
- Utiliser SHAP comme outil de **validation** : fuite (feature dominante), bug (sens de l'effet), feature inutile
- LIME tabulaire et texte ; comparer avec SHAP, tester la stabilité, en tirer les limites
- Équité par segment : ciblage, rappel et raisons du modèle comparés par tranche d'âge et par pays

## Étapes
1. SHAP global + audit + sens des effets (15 min).
2. SHAP sur le modèle « avec fuite » (10 min).
3. Un client à risque : waterfall SHAP, LIME tabulaire, LIME texte (15 min).
4. **Équité** (10 min) : `fairness_report` par `age_band` et `country`, `shap_by_group` ; alerte si
   `ratio_ciblage` < 0,8 ou `ecart_rappel` > 0,1, puis explication de l'écart.
5. Rapport d'explicabilité d'une page, joint au run MLflow (10 min).

## Livrable
Rapport d'explicabilité (global, sens, un cas local, équité, limites) : support de la soutenance.
