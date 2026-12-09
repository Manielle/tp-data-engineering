"""fe_lib : bibliothèque du module Feature engineering & explicabilité (fil rouge : churn ShopFlow).

Organisation :
  data.py       génère 12 mois d'historique ShopFlow (clients, commandes, avis) avec un vrai signal de churn
  labels.py     définit la cible au bon moment (snapshots, horizon, censure) : CURATING des données d'entraînement
  features.py   features point-in-time : RFM, fenêtres glissantes, lags, calendrier, interactions, texte
  encoding.py   encodages de forte cardinalité (fréquence, target, leave-one-out) et leurs fuites
  pipeline.py   pipeline sklearn reproductible (ColumnTransformer) + modèles
  selection.py  sélection de variables : filtres, modèles, wrappers
  explain.py    SHAP (global, local) et LIME (tabulaire, texte)
  tracking.py   MLflow : datasets, fiche de features, model card, registry
  feast_export.py  export des features vers le feature store Feast
"""
import os

DATA_DIR = os.getenv("FE_DATA_DIR", "/opt/data/fe")
SEED = 42
