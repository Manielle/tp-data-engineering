-- =============================================================================
-- Initialisation PostgreSQL : 3 bases distinctes, 3 utilisateurs distincts
--   airflow : métadonnées Airflow
--   shop    : base SOURCE "opérationnelle" (catalogue produits) -> extraction incrémentale
--   dwh     : entrepôt cible (tables gold chargées en fin de pipeline)
-- =============================================================================
CREATE USER airflow WITH PASSWORD 'airflow';
CREATE DATABASE airflow OWNER airflow;

CREATE USER shop WITH PASSWORD 'shop';
CREATE DATABASE shop OWNER shop;

CREATE USER dwh WITH PASSWORD 'dwh';
CREATE DATABASE dwh OWNER dwh;

\connect shop
SET ROLE shop;

CREATE TABLE products (
    product_id   VARCHAR(10) PRIMARY KEY,
    name         TEXT        NOT NULL,
    category     TEXT,
    unit_price   NUMERIC(10, 2),
    active       BOOLEAN     NOT NULL DEFAULT TRUE,
    updated_at   TIMESTAMP   NOT NULL DEFAULT now()
);

-- 500 produits, avec quelques anomalies volontaires pour le TP qualité :
--   * catégorie manquante (1 produit sur 47)
--   * prix négatif (1 produit sur 97)
--   * catégories mal saisies ("electronique " / "Electronique")
INSERT INTO products (product_id, name, category, unit_price, updated_at)
SELECT
    'P' || lpad(i::text, 4, '0'),
    'Produit ' || i,
    CASE
        WHEN i % 47 = 0 THEN NULL
        WHEN i % 61 = 0 THEN 'electronique '
        ELSE (ARRAY['Electronique','Maison','Sport','Beauté','Livres','Jardin','Mode','Jouets'])[1 + (i % 8)]
    END,
    CASE WHEN i % 97 = 0 THEN -9.99 ELSE round((5 + (i * 37 % 495))::numeric + 0.99, 2) END,
    timestamp '2026-01-01' + (i || ' hours')::interval
FROM generate_series(1, 500) AS s(i);

CREATE INDEX idx_products_updated_at ON products (updated_at);

-- Fonction utilitaire pour le TP "extraction incrémentale" :
-- SELECT shop_simulate_updates(20);  -> modifie 20 produits "maintenant"
CREATE OR REPLACE FUNCTION shop_simulate_updates(n INT) RETURNS INT AS $$
    WITH picked AS (
        SELECT product_id FROM products ORDER BY random() LIMIT n
    )
    UPDATE products p
       SET unit_price = round((p.unit_price * (0.9 + random() * 0.2))::numeric, 2),
           updated_at = now()
      FROM picked
     WHERE p.product_id = picked.product_id
    RETURNING 1;
    SELECT n;
$$ LANGUAGE sql;

RESET ROLE;
