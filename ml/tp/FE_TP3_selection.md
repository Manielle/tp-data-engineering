# TP FE-3 : Sélectionner les features pertinentes (J2, 9h-11h, dont 30 min de cours)

Notebook : `03_selection_features.ipynb` · Code : `fe_lib/selection.py`

## Objectifs
- Comprendre pourquoi trop de features dégradent un modèle (dimensionnalité, multicolinéarité, bruit)
- Appliquer filtres (variance, corrélation, chi², VIF), méthodes embarquées (RF, permutation, Lasso)
  et wrappers (RFECV, forward), et comparer leur coût
- Décider d'une liste finale et la justifier, chaque option étant tracée dans MLflow

## Étapes
1. Filtres (20 min) : `correlated_pairs`, `vif` ; expliquer les VIF infinis.
2. Embarquées (20 min) : importance d'impureté vs permutation sur la validation.
3. Wrappers (15 min) : mesurer le temps de RFECV et de la sélection forward.
4. Comparaison (35 min) : 6 sélections évaluées et tracées, vote de stabilité, décision.

## Livrable
Liste finale de features + 3 phrases de justification (performance, parcimonie, stabilité, coût).
