"""Définitions Feast : entité client + vue de features churn.

Les listes de colonnes viennent de fe_lib.features (source de vérité unique, cf. PYTHONPATH).
`feast apply` (depuis ce dossier) enregistre ces définitions dans le registry.
"""
from datetime import timedelta

from feast import Entity, FeatureView, Field, FileSource, ValueType
from feast.types import Float64, String

from fe_lib.features import CAT_HIGH, CAT_LOW, NUMERIC, TEXT

customer = Entity(
    name="customer",
    join_keys=["customer_id"],
    value_type=ValueType.STRING,
    description="Client ShopFlow (identifiant pseudonyme)",
)

customer_features_source = FileSource(
    name="customer_features_source",
    path="/opt/data/fe/feast/customer_features.parquet",
    timestamp_field="event_timestamp",
    created_timestamp_column="created_at",
)

customer_churn_features = FeatureView(
    name="customer_churn_features",
    entities=[customer],
    ttl=timedelta(days=45),        # au-delà, une valeur est jugée périmée (snapshots mensuels)
    schema=[Field(name=c, dtype=Float64) for c in NUMERIC]
    + [Field(name=c, dtype=String) for c in CAT_LOW + CAT_HIGH + [TEXT]],
    online=True,
    source=customer_features_source,
    tags={"domaine": "churn", "proprietaire": "equipe-data", "point_in_time": "snapshot_date"},
)
