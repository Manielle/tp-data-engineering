-- =====================================================================
-- Modèle en étoile ShopFlow (base dwh) : requêtes du TP 3, partie B
-- Connexion : docker compose exec postgres psql -U dwh -d dwh
-- Grain de fact_sales : UNE ligne de commande (order_id = dimension dégénérée)
-- =====================================================================

-- 0. Vérifier le grain : chaque order_id apparaît une seule fois
SELECT count(*) AS lignes, count(DISTINCT order_id) AS commandes FROM fact_sales;

-- 1. Chiffre d'affaires payé par mois et catégorie (fait + 2 dimensions)
SELECT d.year, d.month, p.category,
       round(sum(f.amount)::numeric, 2) AS revenue,
       count(*)                         AS orders
FROM fact_sales f
JOIN dim_date    d USING (date_key)
JOIN dim_product p USING (product_key)
WHERE f.status = 'paid'
GROUP BY d.year, d.month, p.category
ORDER BY d.year, d.month, revenue DESC;

-- 2. Panier moyen par tranche d'âge et canal (attributs non identifiants)
SELECT c.age_band, ch.channel,
       round(avg(f.amount)::numeric, 2) AS panier_moyen,
       count(*)                         AS orders
FROM fact_sales f
JOIN dim_customer c  USING (customer_key)
JOIN dim_channel  ch USING (channel_key)
WHERE f.status = 'paid'
GROUP BY c.age_band, ch.channel
ORDER BY c.age_band, ch.channel;

-- 3. Membre « inconnu » : part des ventes sans client référencé (clé -1)
SELECT round((100.0 * sum(CASE WHEN customer_key = -1 THEN amount ELSE 0 END) / sum(amount))::numeric, 2) AS pct_ca_inconnu
FROM fact_sales WHERE status = 'paid';

-- 4. Week-end vs semaine : une question métier = un attribut de dim_date
SELECT d.is_weekend, round(sum(f.amount)::numeric, 2) AS revenue,
       round(sum(f.amount)::numeric / count(DISTINCT d.date_key), 2) AS revenue_par_jour
FROM fact_sales f JOIN dim_date d USING (date_key)
WHERE f.status = 'paid'
GROUP BY d.is_weekend;

-- 5. Cohérence avec l'agrégat historique daily_revenue (même total attendu)
SELECT (SELECT round(sum(amount)::numeric, 2) FROM fact_sales WHERE status = 'paid') AS total_etoile,
       (SELECT round(sum(revenue)::numeric, 2) FROM daily_revenue)                  AS total_agregat;

-- 6. Version « flocon » de la requête 1 (à écrire) : si category était normalisée
--    dans dim_category(category_key, category), combien de jointures faudrait-il ?
