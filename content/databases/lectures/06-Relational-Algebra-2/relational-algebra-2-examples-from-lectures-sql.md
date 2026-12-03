# Relational Algebra 2 - SQL Examples
```sql
-- =============================================================================
-- Lecture 6 · Relational algebra II, query trees and relational calculus
-- File:   06-relational-algebra-2-slides-zdravevski-examples.sql
-- Slides: 06-relational-algebra-2-slides-zdravevski-en.pdf (English) and 06-relational-algebra-2-slides-zdravevski-mk.pdf (Macedonian);
--         both have the same slide numbers. "(slide N)" and "-- slide N" below point to them.
--
-- Run first, once (the script comes with Lecture 1):
--   createdb finkieats
--   psql -d finkieats -f 01-er-model-slides-zdravevski-finkieats.sql
-- Then:
--   psql -d finkieats -f 06-relational-algebra-2-slides-zdravevski-examples.sql
-- =============================================================================
\set ON_ERROR_STOP on
\pset footer off
SET timezone = 'Europe/Skopje';

-- ÷  DIVISION: customers who have ordered from EVERY restaurant in Skopje   (slides 4-5)
--    π customer_id, restaurant_id (customer_order)  ÷  π id (σ city = 'Skopje' (restaurant))
-- (a) "there is no Skopje restaurant that this customer has not ordered from"
SELECT c.id, c.full_name
FROM customer c
WHERE NOT EXISTS (
        SELECT 1 FROM restaurant r
        WHERE r.city = 'Skopje'
          AND NOT EXISTS (SELECT 1 FROM customer_order o
                          WHERE o.customer_id = c.id AND o.restaurant_id = r.id));
-- (b) by counting
SELECT o.customer_id
FROM customer_order o JOIN restaurant r ON r.id = o.restaurant_id
WHERE r.city = 'Skopje'
GROUP BY o.customer_id
HAVING count(DISTINCT o.restaurant_id) = (SELECT count(*) FROM restaurant WHERE city = 'Skopje');
-- the dividend, to see why: which restaurants did each customer order from?
SELECT customer_id, array_agg(DISTINCT restaurant_id ORDER BY restaurant_id) AS restaurants
FROM customer_order GROUP BY customer_id ORDER BY customer_id;

-- γ  GROUPING AND AGGREGATION   (slide 6)
--    restaurant_id γ COUNT(*), SUM(delivery_fee), AVG(tip) (customer_order)
SELECT restaurant_id, count(*) AS orders, sum(delivery_fee) AS fees, round(avg(tip), 2) AS avg_tip
FROM customer_order GROUP BY restaurant_id ORDER BY restaurant_id;
-- no grouping attributes: one tuple for the whole relation
SELECT count(*) AS items, min(price), max(price), round(avg(price), 2) AS avg FROM menu_item;

-- OUTER JOINS: restaurants with their orders, keeping restaurants without any   (slides 7-8)
--    restaurant ⟕ id = restaurant_id customer_order
SELECT r.id, r.name, o.id AS order_id, o.status
FROM restaurant r LEFT JOIN customer_order o ON o.restaurant_id = r.id
WHERE r.id >= 5 ORDER BY r.id, o.id;
-- orders per restaurant, including zero
SELECT r.name, count(o.id) AS orders
FROM restaurant r LEFT JOIN customer_order o ON o.restaurant_id = r.id
GROUP BY r.id, r.name ORDER BY orders DESC, r.name;
-- full outer join: couriers and active orders, unmatched rows from both sides
SELECT k.full_name AS courier, o.id AS order_id, o.status
FROM courier k FULL JOIN (SELECT * FROM customer_order WHERE status IN ('placed', 'preparing', 'on_the_way')) o
     ON o.courier_id = k.id
ORDER BY k.id NULLS LAST, o.id;

-- ⋉ SEMI-JOIN and ▷ ANTI-JOIN   (slide 9)
SELECT full_name FROM customer c            -- customers who have a review (each once)
WHERE EXISTS (SELECT 1 FROM customer_order o JOIN review v ON v.customer_order_id = o.id WHERE o.customer_id = c.id)
ORDER BY 1;
SELECT full_name FROM customer c            -- customers with no orders at all
WHERE NOT EXISTS (SELECT 1 FROM customer_order o WHERE o.customer_id = c.id);
SELECT m.name FROM menu_item m              -- menu items never ordered
WHERE NOT EXISTS (SELECT 1 FROM order_item oi WHERE oi.menu_item_id = m.id) ORDER BY 1;

-- RECURSIVE CLOSURE: everyone referred, directly or indirectly, by Ana (not expressible in basic algebra)   (slide 10)
WITH RECURSIVE chain AS (
    SELECT id, full_name, 1 AS level FROM customer WHERE referred_by_id = 1
    UNION ALL
    SELECT c.id, c.full_name, ch.level + 1
    FROM customer c JOIN chain ch ON c.referred_by_id = ch.id
)
SELECT level, full_name FROM chain ORDER BY level, full_name;

-- QUERY TREES: customers who ordered a drink in October   (slides 13-17)
\echo
\echo '--- the query'
SELECT DISTINCT c.full_name
FROM customer c
JOIN customer_order o ON o.customer_id = c.id
JOIN order_item oi    ON oi.customer_order_id = o.id
JOIN menu_item m      ON m.id = oi.menu_item_id
WHERE m.category = 'drink' AND o.placed_at >= '2026-10-01'
ORDER BY 1;

\echo '--- the plan PostgreSQL chose'
EXPLAIN (COSTS OFF)
SELECT DISTINCT c.full_name
FROM customer c
JOIN customer_order o ON o.customer_id = c.id
JOIN order_item oi    ON oi.customer_order_id = o.id
JOIN menu_item m      ON m.id = oi.menu_item_id
WHERE m.category = 'drink' AND o.placed_at >= '2026-10-01';

\echo '--- the same query written "the slow way" gets the same plan'
EXPLAIN (COSTS OFF)
SELECT DISTINCT c.full_name
FROM customer c, customer_order o, order_item oi, menu_item m
WHERE o.customer_id = c.id AND oi.customer_order_id = o.id AND m.id = oi.menu_item_id
  AND m.category = 'drink' AND o.placed_at >= '2026-10-01';

-- RELATIONAL CALCULUS examples, in SQL   (slides 19-21)
-- { t.full_name | customer(t) AND (EXISTS o)(customer_order(o) AND o.customer_id = t.id AND o.tip > 40) }
SELECT t.full_name FROM customer t
WHERE EXISTS (SELECT 1 FROM customer_order o WHERE o.customer_id = t.id AND o.tip > 40) ORDER BY 1;
-- { r.name | restaurant(r) AND (FORALL m)(NOT menu_item(m) OR m.restaurant_id <> r.id OR m.is_vegetarian) }
SELECT r.name FROM restaurant r
WHERE NOT EXISTS (SELECT 1 FROM menu_item m WHERE m.restaurant_id = r.id AND NOT m.is_vegetarian);

```