# Projet et soutenance : évaluation du module (J2, 14h15-17h)

## Planning
| Heure | Activité |
|---|---|
| 14h15 - 15h30 | Finalisation en binôme du livrable |
| **15h30 - 17h00** | **Soutenances** : 6 min par binôme (15 binômes) |

## Livrable à finaliser (le run MLflow `candidat_production` du binôme)
1. **Définition du problème** : population, date de décision, cible, horizon, découpage temporel
2. **Features** : au moins une feature métier personnelle, fiche de features loguée dans le run
3. **Sélection** argumentée (TP FE-3), avec la comparaison des runs MLflow
4. **Explicabilité** : rapport d'une page (SHAP global et local, LIME, équité, limites), figures dans le run
5. **Model card** et version dans le registry (promue ou non, et pourquoi)
6. **Prédiction servie** par l'API pour un client, visible dans Grafana et dans Jaeger (sa trace)

## Bonus (au plus +1 point sur la note collective, plafonnée à 12)
Pour les binômes en avance ; un seul bonus suffit, la qualité compte plus que le nombre.
- **Dérive** : calculer le PSI des 5 features principales entre l'entraînement et les features servies
  (online store), et dire à partir de quel seuil vous réentraîneriez.
- **Contrat d'entrée** : bornes de chaque feature tirées de la fiche de features, contrôlées avant la
  prédiction (rejet compté dans une métrique et marqué dans le span `features.check`).
- **Tests** : 3 tests `pytest` sur `fe_lib` (pas de donnée postérieure au snapshot, `Winsorizer` appris
  sur le train seulement, colonnes attendues en sortie du pipeline).

## Déroulé d'une soutenance (6 min)
1. **Démo (3 min)**, binôme : le run dans MLflow (métriques, fiche de features, model card, figures),
   la version dans le registry, un appel à l'API. Pas de slides.
2. **Questions individuelles (3 min)** : chaque étudiant répond seul à une question tirée par le formateur,
   sur une partie qu'il n'a pas présentée.

## Grille (/20 par étudiant)
**Collectif : 12 points**

| Critère | Points |
|---|---|
| Problème bien posé, cible et découpage sans fuite (curating) | 3 |
| Qualité et pertinence des features (dont la feature métier) | 2 |
| Sélection argumentée, runs MLflow comparables | 2 |
| Explicabilité utilisée pour valider les features | 3 |
| Documentation et cycle de vie : fiche de features, model card, registry, serving | 2 |

**Individuel : 8 points**

| Critère | Points |
|---|---|
| Exactitude technique de la réponse | 4 |
| Justification d'un choix | 2 |
| Recul : limites, éthique, passage en production | 2 |
