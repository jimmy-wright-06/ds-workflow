# Relational Algebra 1 - SQL Examples
```sql
-- =============================================================================
-- Lecture 5 · Relational algebra I — every algebra expression from the slides, written in SQL
-- File:   05-relational-algebra-1-slides-zdravevski-examples.sql
-- Slides: 05-relational-algebra-1-slides-zdravevski-en.pdf (English) and 05-relational-algebra-1-slides-zdravevski-mk.pdf (Macedonian);
--         both have the same slide numbers. "(slide N)" and "-- slide N" below point to them.
--
-- Run first, once (the script comes with Lecture 1):
--   createdb finkieats
--   psql -d finkieats -f 01-er-model-slides-zdravevski-finkieats.sql
-- Then:
--   psql -d finkieats -f 05-relational-algebra-1-slides-zdravevski-examples.sql
-- =============================================================================
\set ON_ERROR_STOP on
\pset footer off

-- σ  SELECT: vegetarian items of Carsija Grill   (slide 6)
--    σ restaurant_id = 2 AND is_vegetarian (menu_item)
SELECT id, restaurant_id, name, category, price, is_vegetarian
FROM menu_item WHERE restaurant_id = 2 AND is_vegetarian;

-- π  PROJECT: duplicates disappear (6 restaurants, 2 cities)   (slide 8)
--    π city (restaurant)
SELECT DISTINCT city FROM restaurant;

-- π after σ: name and price of vegetarian main dishes under 200 MKD   (slide 9)
--    π name, price ( σ is_vegetarian AND category = 'main' AND price < 200 (menu_item) )
SELECT DISTINCT name, price FROM menu_item
WHERE is_vegetarian AND category = 'main' AND price < 200 ORDER BY price;

-- generalized projection: computed columns   (slide 11)
--    π customer_order_id, menu_item_id, quantity * unit_price -> line_total (order_item)
SELECT customer_order_id, menu_item_id, quantity * unit_price AS line_total
FROM order_item WHERE customer_order_id = 7;

-- set operations on customer ids   (slides 13-14)
--    PIZZA := π customer_id (σ restaurant_id = 3 (customer_order))
--    SUSHI := π customer_id (σ restaurant_id = 4 (customer_order))
SELECT 'PIZZA' AS rel, array_agg(DISTINCT customer_id ORDER BY customer_id) AS ids FROM customer_order WHERE restaurant_id = 3
UNION ALL
SELECT 'SUSHI', array_agg(DISTINCT customer_id ORDER BY customer_id) FROM customer_order WHERE restaurant_id = 4;

SELECT 'UNION' AS op, array_agg(customer_id ORDER BY customer_id) AS ids FROM (
    SELECT customer_id FROM customer_order WHERE restaurant_id = 3
    UNION
    SELECT customer_id FROM customer_order WHERE restaurant_id = 4) u
UNION ALL
SELECT 'INTERSECT', array_agg(customer_id ORDER BY customer_id) FROM (
    SELECT customer_id FROM customer_order WHERE restaurant_id = 3
    INTERSECT
    SELECT customer_id FROM customer_order WHERE restaurant_id = 4) i
UNION ALL
SELECT 'EXCEPT', array_agg(customer_id ORDER BY customer_id) FROM (
    SELECT customer_id FROM customer_order WHERE restaurant_id = 3
    EXCEPT
    SELECT customer_id FROM customer_order WHERE restaurant_id = 4) e;

-- ×  Cartesian product: every customer with every restaurant   (slide 15)
SELECT (SELECT count(*) FROM customer) AS customers,
       (SELECT count(*) FROM restaurant) AS restaurants,
       (SELECT count(*) FROM customer CROSS JOIN restaurant) AS pairs;

-- ⋈  join: each menu item with its restaurant   (slides 17-18)
--    menu_item ⋈ restaurant_id = id restaurant
SELECT m.id, m.name, m.price, m.restaurant_id, r.id AS r_id, r.name AS restaurant, r.cuisine
FROM menu_item m JOIN restaurant r ON m.restaurant_id = r.id
WHERE m.id IN (4, 5, 10, 16, 22) ORDER BY m.id;

-- a three-way join: who ordered Kebapi (10)?   (slides 21-22)
--    π full_name ( customer ⋈ customer_order ⋈ order_item ⋈ σ name = 'Kebapi (10)' (menu_item) )
SELECT DISTINCT c.full_name
FROM customer c
JOIN customer_order o ON o.customer_id = c.id
JOIN order_item oi    ON oi.customer_order_id = o.id
JOIN menu_item m      ON m.id = oi.menu_item_id
WHERE m.name = 'Kebapi (10)' ORDER BY 1;

-- the same query, step by step with named intermediate results   (slides 10 and 21)
WITH kebapi AS (SELECT id FROM menu_item WHERE name = 'Kebapi (10)'),            -- σ, π
     lines  AS (SELECT oi.customer_order_id FROM order_item oi JOIN kebapi k ON k.id = oi.menu_item_id),
     buyers AS (SELECT o.customer_id FROM customer_order o JOIN lines l ON l.customer_order_id = o.id)
SELECT DISTINCT c.full_name FROM customer c JOIN buyers b ON b.customer_id = c.id ORDER BY 1;

-- exercises (solutions)   (slide 25)
-- E1: names of restaurants that sell a dessert
SELECT DISTINCT r.name FROM restaurant r JOIN menu_item m ON m.restaurant_id = r.id WHERE m.category = 'dessert';
-- E2: customers (ids) who ordered from Burek Zora but never from Carsija Grill
SELECT customer_id FROM customer_order WHERE restaurant_id = 1
EXCEPT SELECT customer_id FROM customer_order WHERE restaurant_id = 2;
-- E3: pairs of different menu items with the same price (each pair once)
SELECT a.name, b.name, a.price FROM menu_item a JOIN menu_item b ON a.price = b.price AND a.id < b.id ORDER BY a.price;

```