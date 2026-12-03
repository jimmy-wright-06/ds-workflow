# SQL DML, Views - SQL Examples
```sql
-- =============================================================================
-- Lecture 10 · SQL III: changing data, views, JSON and access control
-- File:   10-sql-dml-views-slides-zdravevski-examples.sql
-- Slides: 10-sql-dml-views-slides-zdravevski-en.pdf (English) and 10-sql-dml-views-slides-zdravevski-mk.pdf (Macedonian);
--         both have the same slide numbers. "(slide N)" and "-- slide N" below point to them.
--
-- Run first, once (the script comes with Lecture 1):
--   createdb finkieats
--   psql -d finkieats -f 01-er-model-slides-zdravevski-finkieats.sql
-- Then:
--   psql -d finkieats -f 10-sql-dml-views-slides-zdravevski-examples.sql
--
-- One transaction, rolled back at the end. Errors are intentional.
-- =============================================================================
\pset footer off
SET timezone = 'Europe/Skopje';
BEGIN;

-- slide 4
\echo '--- 1 INSERT ... RETURNING'
INSERT INTO customer (email, full_name, referred_by_id)
VALUES ('goran@finki.example', 'Goran Lazarov', 1)
RETURNING id, email, created_at::date AS created;

-- slides 4 and 8
\echo '--- 2 multi-row INSERT and INSERT ... SELECT'
INSERT INTO menu_item (restaurant_id, name, category, price, is_vegetarian) VALUES
    (1, 'Simit pogaca', 'main', 60, true),
    (1, 'Boza', 'drink', 50, true)
RETURNING id, name;
-- every customer who has ordered gets a wallet (those who lack one)
INSERT INTO wallet (customer_id, balance)
SELECT DISTINCT o.customer_id, 0 FROM customer_order o
WHERE NOT EXISTS (SELECT 1 FROM wallet w WHERE w.customer_id = o.customer_id)
RETURNING customer_id;

-- slide 5
\echo '--- 3 UPDATE'
UPDATE menu_item SET price = round(price * 1.10, -1)
WHERE restaurant_id = 3 AND category = 'main'
RETURNING name, price;
-- UPDATE with a join: a 100 MKD apology credit for everyone whose order was cancelled
UPDATE wallet w SET balance = w.balance + 100
FROM customer_order o
WHERE o.customer_id = w.customer_id AND o.status = 'cancelled'
RETURNING w.customer_id, w.balance;

-- slide 6
\echo '--- 4 DELETE'
SAVEPOINT s;
DELETE FROM customer_order WHERE status = 'cancelled' RETURNING id;
SELECT count(*) AS payments_left FROM payment WHERE customer_order_id = 11;     -- gone: ON DELETE CASCADE
ROLLBACK TO s;
DELETE FROM courier WHERE id = 1;                                      -- refused: still referenced
ROLLBACK TO s;

-- slide 7
\echo '--- 5 UPSERT: INSERT ... ON CONFLICT'
INSERT INTO wallet (customer_id, balance) VALUES (1, 200)
ON CONFLICT (customer_id) DO UPDATE SET balance = wallet.balance + EXCLUDED.balance
RETURNING customer_id, balance;
INSERT INTO customer (email, full_name) VALUES ('ana@finki.example', 'Ana Again')
ON CONFLICT (email) DO NOTHING;

-- slide 8
\echo '--- 6 a data-modifying CTE: move old orders to an archive in one statement'
CREATE TABLE customer_order_archive (LIKE customer_order);
WITH moved AS (
    DELETE FROM customer_order
    WHERE status = 'delivered' AND placed_at < '2026-09-20'
    RETURNING *
)
INSERT INTO customer_order_archive SELECT * FROM moved;
SELECT (SELECT count(*) FROM customer_order) AS live, (SELECT count(*) FROM customer_order_archive) AS archived;
ROLLBACK TO s;

-- slides 11-13
\echo '--- 7 views'
CREATE VIEW order_summary AS
SELECT o.id AS order_id, o.placed_at, o.status,
       c.full_name AS customer, r.name AS restaurant,
       t.items, t.items_total,
       t.items_total + o.delivery_fee + o.tip AS total
FROM customer_order o
JOIN customer c   ON c.id = o.customer_id
JOIN restaurant r ON r.id = o.restaurant_id
JOIN (SELECT customer_order_id, count(*) AS items, sum(quantity * unit_price) AS items_total
      FROM order_item GROUP BY customer_order_id) t ON t.customer_order_id = o.id;

SELECT order_id, customer, restaurant, items, total FROM order_summary
WHERE status = 'delivered' AND total > 1000 ORDER BY total DESC;

EXPLAIN (COSTS OFF) SELECT customer, total FROM order_summary WHERE order_id = 7;

-- slide 14
\echo '--- 8 an updatable view with CHECK OPTION'
CREATE VIEW skopje_restaurant AS
SELECT id, name, cuisine, city, opened_on FROM restaurant WHERE city = 'Skopje'
WITH CHECK OPTION;
UPDATE skopje_restaurant SET cuisine = 'bakery & coffee' WHERE id = 1 RETURNING id, name, cuisine;
SAVEPOINT v;
UPDATE skopje_restaurant SET city = 'Bitola' WHERE id = 1;
ROLLBACK TO v;

-- slide 15
\echo '--- 9 a materialized view'
CREATE MATERIALIZED VIEW restaurant_stats AS
SELECT r.id, r.name, count(DISTINCT o.id) AS orders, round(avg(v.rating), 2) AS avg_rating,
       coalesce(sum(o.tip), 0) AS tips
FROM restaurant r
LEFT JOIN customer_order o ON o.restaurant_id = r.id AND o.status = 'delivered'
LEFT JOIN review v ON v.customer_order_id = o.id
GROUP BY r.id;
CREATE UNIQUE INDEX ON restaurant_stats (id);
SELECT name, orders, avg_rating FROM restaurant_stats ORDER BY avg_rating DESC NULLS LAST;
INSERT INTO review (customer_order_id, rating) VALUES (18, 1);                -- a new (bad) review for Vegan Vodno
SELECT name, avg_rating AS stale FROM restaurant_stats WHERE id = 5;
REFRESH MATERIALIZED VIEW restaurant_stats;
SELECT name, avg_rating AS refreshed FROM restaurant_stats WHERE id = 5;

-- slides 18-19
\echo '--- 10 JSONB'
ALTER TABLE menu_item ADD COLUMN attrs jsonb NOT NULL DEFAULT '{}';
UPDATE menu_item SET attrs = '{"spicy": true, "allergens": ["gluten"], "kcal": 720}'            WHERE id = 5;
UPDATE menu_item SET attrs = '{"allergens": ["gluten", "milk"], "kcal": 830, "size_cm": 32}'   WHERE id = 10;
UPDATE menu_item SET attrs = '{"allergens": ["fish", "soy"], "pieces": 8, "kcal": 410}'        WHERE id = 16;
UPDATE menu_item SET attrs = '{"vegan": true, "kcal": 520}'                                    WHERE id = 20;

SELECT name, attrs ->> 'kcal' AS kcal, attrs -> 'allergens' AS allergens, attrs ? 'spicy' AS has_spicy
FROM menu_item WHERE attrs <> '{}' ORDER BY id;
SELECT name FROM menu_item WHERE attrs @> '{"allergens": ["gluten"]}';
SELECT name, (attrs ->> 'kcal')::int AS kcal FROM menu_item WHERE (attrs ->> 'kcal')::int > 600 ORDER BY kcal DESC;
SELECT m.name, a.allergen FROM menu_item m, jsonb_array_elements_text(m.attrs -> 'allergens') AS a(allergen)
ORDER BY m.id, a.allergen;
UPDATE menu_item SET attrs = attrs || '{"spicy": false}' WHERE id = 10 RETURNING attrs;
CREATE INDEX menu_item_attrs_gin ON menu_item USING gin (attrs);

-- slide 20
\echo '--- 11 relational rows as a JSON document (what an API returns)'
SELECT jsonb_pretty(jsonb_build_object(
         'order_id', o.id,
         'customer', c.full_name,
         'status',   o.status,
         'items',    (SELECT jsonb_agg(jsonb_build_object('name', m.name, 'qty', oi.quantity) ORDER BY m.name)
                      FROM order_item oi JOIN menu_item m ON m.id = oi.menu_item_id
                      WHERE oi.customer_order_id = o.id))) AS document
FROM customer_order o JOIN customer c ON c.id = o.customer_id WHERE o.id = 3;

-- slides 23-24
\echo '--- 12 roles and privileges'
CREATE ROLE analyst NOLOGIN;
CREATE ROLE support NOLOGIN;
GRANT SELECT ON order_summary, restaurant_stats TO analyst;
GRANT SELECT ON customer, customer_order TO support;
GRANT UPDATE (status) ON customer_order TO support;
SET ROLE analyst;
SELECT count(*) AS analyst_sees_orders FROM order_summary;
SAVEPOINT p;
SELECT email FROM customer LIMIT 1;
ROLLBACK TO p;
SET ROLE support;
UPDATE customer_order SET status = 'preparing' WHERE id = 15;
SAVEPOINT p2;
UPDATE customer_order SET tip = 1000 WHERE id = 15;
ROLLBACK TO p2;
RESET ROLE;

-- slide 25
\echo '--- 13 hiding columns with a view, hiding rows with row-level security'
CREATE VIEW customer_public AS SELECT id, full_name, created_at FROM customer;
GRANT SELECT ON customer_public TO analyst;
CREATE ROLE courier_app NOLOGIN;
GRANT SELECT ON customer_order TO courier_app;
ALTER TABLE customer_order ENABLE ROW LEVEL SECURITY;
CREATE POLICY courier_sees_own ON customer_order
    FOR SELECT TO courier_app
    USING (courier_id = current_setting('app.courier_id')::bigint);
SET ROLE courier_app;
SET LOCAL app.courier_id = '3';
SELECT count(*) AS orders_visible_to_courier_3 FROM customer_order;
RESET ROLE;

ROLLBACK;

```