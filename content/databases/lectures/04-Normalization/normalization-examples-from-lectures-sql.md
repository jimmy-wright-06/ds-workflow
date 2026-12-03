# Normalization - SQL Examples
```sql
-- =============================================================================
-- Lecture 4 · Functional dependencies and normalization
-- File:   04-normalization-slides-zdravevski-examples.sql
-- Slides: 04-normalization-slides-zdravevski-en.pdf (English) and 04-normalization-slides-zdravevski-mk.pdf (Macedonian);
--         both have the same slide numbers. "(slide N)" and "-- slide N" below point to them.
--
-- Run first, once (the script comes with Lecture 1):
--   createdb finkieats
--   psql -d finkieats -f 01-er-model-slides-zdravevski-finkieats.sql
-- Then:
--   psql -d finkieats -f 04-normalization-slides-zdravevski-examples.sql
--
-- Rolled back at the end: the database is left unchanged.
-- =============================================================================
\set ON_ERROR_STOP on
SET timezone = 'Europe/Skopje';
BEGIN;

-- ---------------------------------------------------------------------------
-- 1. The "spreadsheet": one wide table, as a manager would export it   (slides 3-4)
-- ---------------------------------------------------------------------------
CREATE TABLE order_export AS
SELECT o.id            AS order_id,
       c.email         AS customer_email,
       c.full_name     AS customer_name,
       r.name          AS restaurant,
       r.city          AS city,
       m.name          AS item,
       oi.quantity,
       oi.unit_price,
       k.full_name     AS courier,
       k.phone         AS courier_phone
FROM customer_order o
JOIN customer c    ON c.id = o.customer_id
JOIN restaurant r  ON r.id = o.restaurant_id
JOIN order_item oi ON oi.customer_order_id = o.id
JOIN menu_item m   ON m.id = oi.menu_item_id
LEFT JOIN courier k ON k.id = o.courier_id;

SELECT count(*) AS rows, count(DISTINCT order_id) AS orders FROM order_export;

SELECT order_id AS ord, split_part(customer_email, '@', 1) AS email, customer_name, restaurant, city,
       item, quantity AS qty, unit_price AS price, courier, courier_phone
FROM order_export WHERE order_id IN (1, 3, 7) ORDER BY order_id, item;

-- ---------------------------------------------------------------------------
-- 2. Does a functional dependency X -> Y hold in the current state?   (slides 7-9)
--    It is violated if some X value comes with more than one Y value.
-- ---------------------------------------------------------------------------
-- customer_email -> customer_name ?
SELECT customer_email, count(DISTINCT customer_name) AS names
FROM order_export GROUP BY customer_email HAVING count(DISTINCT customer_name) > 1;

-- restaurant -> courier ?   (violated: a restaurant is served by several couriers)
SELECT restaurant, count(DISTINCT courier) AS couriers
FROM order_export GROUP BY restaurant HAVING count(DISTINCT courier) > 1 ORDER BY 1;

-- item -> unit_price holds in today's data, but it is NOT a rule of the business
SELECT item, count(DISTINCT unit_price) AS prices
FROM order_export GROUP BY item HAVING count(DISTINCT unit_price) > 1;

-- ---------------------------------------------------------------------------
-- 3. Update anomaly: Ana changes her name, the application updates one row   (slide 4)
-- ---------------------------------------------------------------------------
SAVEPOINT anomaly;
UPDATE order_export SET customer_name = 'Ana Petrova-Ilieva'
WHERE order_id = 19 AND item = 'Miso soup';
SELECT customer_email, count(DISTINCT customer_name) AS names, string_agg(DISTINCT customer_name, ' / ') AS which
FROM order_export GROUP BY customer_email HAVING count(DISTINCT customer_name) > 1;
ROLLBACK TO anomaly;

-- Deletion anomaly: Ivana's only order is #14; deleting it deletes Ivana   (slide 4)
SELECT count(*) AS ivana_rows FROM order_export WHERE customer_name = 'Ivana Kostova';
-- Insertion anomaly: Ohrid Riba and Filip have no orders, so they are simply not in the table
SELECT count(*) AS ohrid_riba_rows FROM order_export WHERE restaurant = 'Ohrid Riba';

-- ---------------------------------------------------------------------------
-- 4. BCNF decomposition by projection (SELECT DISTINCT)   (slides 21-22)
-- ---------------------------------------------------------------------------
CREATE TABLE n_customer   AS SELECT DISTINCT customer_email, customer_name FROM order_export;
CREATE TABLE n_restaurant AS SELECT DISTINCT restaurant, city FROM order_export;
CREATE TABLE n_courier    AS SELECT DISTINCT courier, courier_phone FROM order_export WHERE courier IS NOT NULL;
CREATE TABLE n_customer_order AS SELECT DISTINCT order_id, customer_email, restaurant, courier FROM order_export;
CREATE TABLE n_order_item     AS SELECT order_id, item, quantity, unit_price FROM order_export;

SELECT (SELECT count(*) FROM n_customer)   AS customers,
       (SELECT count(*) FROM n_restaurant) AS restaurants,
       (SELECT count(*) FROM n_courier)    AS couriers,
       (SELECT count(*) FROM n_customer_order) AS orders,
       (SELECT count(*) FROM n_order_item)     AS order_items;

-- Lossless? Join the pieces back and compare with the original (both differences must be empty).   (slides 22 and 24)
CREATE VIEW rejoined AS
SELECT o.order_id, o.customer_email, c.customer_name, o.restaurant, r.city,
       i.item, i.quantity, i.unit_price, o.courier, k.courier_phone
FROM n_customer_order o
JOIN n_customer c   USING (customer_email)
JOIN n_restaurant r USING (restaurant)
JOIN n_order_item i USING (order_id)
LEFT JOIN n_courier k USING (courier);

SELECT (SELECT count(*) FROM (TABLE order_export EXCEPT TABLE rejoined) x) AS lost_rows,
       (SELECT count(*) FROM (TABLE rejoined EXCEPT TABLE order_export) x) AS spurious_rows;

-- ---------------------------------------------------------------------------
-- 5. A lossy decomposition: the common attribute (restaurant) is not a key of either part   (slide 25)
-- ---------------------------------------------------------------------------
CREATE TABLE bad_1 AS SELECT DISTINCT order_id, restaurant FROM order_export;
CREATE TABLE bad_2 AS SELECT DISTINCT restaurant, item, quantity FROM order_export;

SELECT (SELECT count(*) FROM (SELECT DISTINCT order_id, restaurant, item, quantity FROM order_export) x) AS original_rows,
       (SELECT count(*) FROM bad_1 JOIN bad_2 USING (restaurant)) AS rows_after_join;

SELECT order_id, restaurant, item, quantity,
       EXISTS (SELECT 1 FROM order_export e
               WHERE e.order_id = j.order_id AND e.item = j.item AND e.quantity = j.quantity) AS real
FROM (bad_1 JOIN bad_2 USING (restaurant)) j
WHERE order_id = 9 ORDER BY item, quantity;

ROLLBACK;

```