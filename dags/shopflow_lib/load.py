"""Chargement des tables gold dans l'entrepôt PostgreSQL (compétence C1.9)."""
from __future__ import annotations

import logging
from pathlib import Path

import pandas as pd

log = logging.getLogger(__name__)
COPY_THRESHOLD = 100_000
BATCH_ROWS = 200_000


def _copy_csv(cur, sql: str, data: str) -> None:
    """COPY ... FROM STDIN avec l'un ou l'autre pilote PostgreSQL.

    psycopg2 expose cursor.copy_expert(sql, fichier) ; psycopg 3 expose cursor.copy(sql)
    (gestionnaire de contexte + write). Le pilote réellement chargé dépend de l'image Airflow.
    """
    if hasattr(cur, "copy_expert"):                 # psycopg2
        import io
        cur.copy_expert(sql, io.StringIO(data))
    else:                                           # psycopg 3
        with cur.copy(sql) as copy:
            copy.write(data)


def _copy_replace(engine, table: str, dataset) -> int:
    """DROP + CREATE + COPY dans UNE transaction : les lecteurs ne voient jamais de table à moitié vide.

    La table est lue PAR LOTS (pyarrow) : la mémoire du worker Airflow reste bornée (~ un lot),
    quel que soit le volume (3 M de lignes en mode standard).
    """
    import io
    empty = dataset.schema.empty_table().to_pandas()
    ddl = pd.io.sql.get_schema(empty, table, con=engine)   # CREATE TABLE avec les types PostgreSQL
    cols = ", ".join(f'"{c}"' for c in empty.columns)
    raw = engine.raw_connection()                           # connexion DBAPI (psycopg2 ou psycopg 3)
    n = 0
    try:
        with raw.cursor() as cur:
            cur.execute(f'DROP TABLE IF EXISTS "{table}"')
            cur.execute(ddl)
            for batch in dataset.to_batches(batch_size=BATCH_ROWS):
                buf = io.StringIO()
                # entiers avec NULL : garder des entiers (sinon pandas écrit « 12.0 », refusé par COPY)
                batch.to_pandas(integer_object_nulls=True).to_csv(buf, index=False, header=False)
                _copy_csv(cur, f'COPY "{table}" ({cols}) FROM STDIN WITH (FORMAT csv)', buf.getvalue())
                n += batch.num_rows
        raw.commit()
    except Exception:
        raw.rollback()
        raise
    finally:
        raw.close()
    return n


def load_gold_tables(engine, gold_dir: Path) -> dict[str, int]:
    """Charge chaque dossier gold/<table> dans dwh.<table>.

    Stratégie "full refresh" (if_exists="replace") : simple et IDEMPOTENTE
    (rejouer la tâche donne le même résultat). Pour de gros volumes on préférerait
    un chargement incrémental (MERGE / INSERT ... ON CONFLICT) par partition.
    Les tables volumineuses (fact_sales : une ligne par commande) passent par COPY,
    10 à 50 fois plus rapide que des INSERT, lot par lot pour borner la mémoire.
    """
    import pyarrow.dataset as pads

    loaded: dict[str, int] = {}
    for table_dir in sorted(p for p in gold_dir.iterdir() if p.is_dir()):
        dataset = pads.dataset(table_dir, format="parquet")    # ignore _SUCCESS et fichiers cachés
        n = dataset.count_rows()
        if n > COPY_THRESHOLD:
            n = _copy_replace(engine, table_dir.name, dataset)
        else:
            dataset.to_table().to_pandas().to_sql(table_dir.name, engine, if_exists="replace", index=False,
                                                  chunksize=5_000, method="multi")
        loaded[table_dir.name] = n
        log.info("dwh.%s : %s lignes", table_dir.name, n)
    return loaded
