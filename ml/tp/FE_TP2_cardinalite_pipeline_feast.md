# TP FE-2 : Cardinalité, texte, outliers, pipeline et feature store (J1, 13h30-17h)

Notebook : `02_cardinalite_texte_pipeline_feast.ipynb` · Code : `fe_lib/encoding.py`, `fe_lib/pipeline.py`

## Objectifs
- Encoder une variable à ~600 modalités (frequency, target, leave-one-out) et mesurer la fuite de chacun
- Transformer le texte des avis en features (indicateurs, TF-IDF + SVD ; embeddings pré-calculés en option)
- Traiter les outliers (winsorisation, log, indicateur)
- Encapsuler toutes les transformations dans un pipeline sklearn reproductible (ColumnTransformer)
- Définir les features dans le feature store Feast et vérifier la jointure point-in-time

## Étapes
1. Encodages et fuite (35 min) : `smoothed_target_encode`, `leave_one_out_encode`, `leakage_demo`.
2. Texte et outliers (35 min) : indicateurs, TF-IDF + SVD, **embeddings pré-calculés**
   (voisins sémantiques, avis jamais vu), winsorisation et log.
3. Pipeline (45 min) : `build_preprocessor`, 6 runs MLflow (3 modèles × 2 encodages), puis 3 runs
   `text_mode` = tfidf / embedding / both ; lecture métier des métriques.
4. Feast (35 min) : `export_features`, `feast apply`, `get_historical_features` comparé au calcul pandas.

## Livrable
`encoding.py` et `pipeline.py` complétés, comparaison des runs MLflow, `feast apply` réussi.
