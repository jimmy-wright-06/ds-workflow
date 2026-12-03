# SQL Aggregation, Subqueries - SQL Examples
```sql
-- =============================================================================
-- Lecture 8 · SQL I: data definition and basic queries
-- File:   08-sql-ddl-queries-slides-zdravevski-examples.sql
-- Slides: 08-sql-ddl-queries-slides-zdravevski-en.pdf (English) and 08-sql-ddl-queries-slides-zdravevski-mk.pdf (Macedonian);
--         both have the same slide numbers. "(slide N)" and "-- slide N" below point to them.
--
-- Run first, once (the script comes with Lecture 1):
--   createdb finkieats
--   psql -d finkieats -f 01-er-model-slides-zdravevski-finkieats.sql
-- Then:
--   psql -d finkieats -f 08-sql-ddl-queries-slides-zdravevski-examples.sql
--
-- Part A (DDL) runs in a transaction that is rolled back; Part B only reads.
-- =============================================================================
\pset footer off
SET timezone = 'Europe/Skopje';

-- ===================================================================== A. DDL   (slides 5-11)
BEGIN;

CREATE TABLE promo_code (
    id            bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    code          text         NOT NULL,
    discount_pct  numeric(4,1) NOT NULL,
    valid_from    date         NOT NULL DEFAULT current_date,
    valid_to      date         NOT NULL,
    restaurant_id bigint       REFERENCES restaurant (id) ON DELETE CASCADE,   -- NULL = valid everywhere
    created_at    timestamptz  NOT NULL DEFAULT now(),
    CONSTRAINT promo_code_code_uq     UNIQUE (code),
    CONSTRAINT promo_code_discount_ck CHECK (discount_pct > 0 AND discount_pct <= 50),
    CONSTRAINT promo_code_period_ck   CHECK (valid_to >= valid_from)
);
COMMENT ON TABLE promo_code IS 'Discount codes; restaurant_id NULL means platform-wide';

INSERT INTO promo_code (code, discount_pct, valid_to) VALUES ('FINKI10', 10, '2026-12-31');
INSERT INTO promo_code (code, discount_pct, valid_to, restaurant_id)
VALUES ('PIZZA20', 20, '2026-10-31', 3) RETURNING id, code, valid_from, created_at::date;

SAVEPOINT s;
INSERT INTO promo_code (code, discount_pct, valid_to) VALUES ('GREEDY', 80, '2026-12-31');
ROLLBACK TO s;

-- schema evolution   (slides 9-10)
ALTER TABLE customer_order ADD COLUMN promo_code_id bigint REFERENCES promo_code (id);
ALTER TABLE promo_code     ADD COLUMN max_uses integer CHECK (max_uses > 0);
ALTER TABLE promo_code     RENAME COLUMN discount_pct TO discount_percent;
ALTER TABLE promo_code     ALTER COLUMN valid_to SET DEFAULT (current_date + 30);
ALTER TABLE promo_code     DROP CONSTRAINT promo_code_period_ck;

-- a generated column: always consistent, never written by hand   (slide 8)
ALTER TABLE order_item ADD COLUMN line_total numeric(10,2) GENERATED ALWAYS AS (quantity * unit_price) STORED;
SELECT customer_order_id, menu_item_id, quantity, unit_price, line_total FROM order_item WHERE customer_order_id = 7;

-- idempotent statements: safe to run twice   (slide 11)
CREATE TABLE IF NOT EXISTS promo_code (id bigint);
CREATE INDEX IF NOT EXISTS promo_code_restaurant_idx ON promo_code (restaurant_id);
ALTER TABLE promo_code ADD COLUMN IF NOT EXISTS max_uses integer;
DROP TABLE IF EXISTS no_such_table;

\d promo_code

ROLLBACK;                          -- DDL is transactional in PostgreSQL: everything above is undone
SELECT to_regclass('promo_code') AS promo_code_after_rollback;

-- ===================================================================== B. Queries   (slides 13-27)
-- slide 13
\echo '--- Q1 rows and columns'
SELECT name, cuisine, city FROM restaurant WHERE city = 'Skopje' ORDER BY name;

-- slide 15
\echo '--- Q2 expressions and aliases'
SELECT name, price, round(price / 61.5, 2) AS price_eur, price * 1.18 AS with_vat
FROM menu_item WHERE restaurant_id = 3 ORDER BY price DESC;

-- slide 15
\echo '--- Q3 DISTINCT, ORDER BY, LIMIT'
SELECT DISTINCT category FROM menu_item ORDER BY category;
SELECT name, price FROM menu_item ORDER BY price DESC, name LIMIT 3;

-- slide 16
\echo '--- Q4 conditions'
SELECT name, category, price FROM menu_item
WHERE price BETWEEN 100 AND 200 AND category IN ('side', 'dessert') ORDER BY price;
SELECT name FROM menu_item WHERE name ILIKE 'burek%' OR name LIKE '%salata';

-- slide 17
\echo '--- Q5 dates and times'
SELECT id, placed_at, delivered_at - placed_at AS delivery_time,
       to_char(placed_at, 'Dy DD Mon HH24:MI') AS pretty, extract(hour FROM placed_at) AS hour
FROM customer_order
WHERE placed_at >= '2026-10-05' AND placed_at < '2026-10-07' ORDER BY placed_at;

-- slide 18
\echo '--- Q6 NULL'
SELECT count(*) AS equals_null FROM customer WHERE phone = NULL;
SELECT full_name, phone FROM customer WHERE phone IS NULL;
SELECT full_name, coalesce(phone, '(no phone)') AS phone FROM customer WHERE id >= 6 ORDER BY id;
SELECT count(*) AS customers, count(phone) AS with_phone, count(referred_by_id) AS referred FROM customer;
SELECT (NULL = NULL) AS eq, (NULL <> 1) AS neq, (NULL AND false) AS and_false, (NULL OR true) AS or_true,
       (NULL IS NOT DISTINCT FROM NULL) AS not_distinct;

-- slide 21
\echo '--- Q7 inner join'
SELECT o.id, c.full_name AS customer, r.name AS restaurant, o.status
FROM customer_order o
JOIN customer c   ON c.id = o.customer_id
JOIN restaurant r ON r.id = o.restaurant_id
WHERE o.placed_at >= '2026-10-06' ORDER BY o.id;

-- slide 22
\echo '--- Q8 four tables: the lines of order 7'
SELECT c.full_name, m.name AS item, oi.quantity, oi.unit_price, oi.quantity * oi.unit_price AS line_total
FROM customer_order o
JOIN customer c    ON c.id = o.customer_id
JOIN order_item oi ON oi.customer_order_id = o.id
JOIN menu_item m   ON m.id = oi.menu_item_id
WHERE o.id = 7;

-- slides 23-24
\echo '--- Q9 left join: keep rows without a partner'
SELECT o.id, o.status, k.full_name AS courier
FROM customer_order o LEFT JOIN courier k ON k.id = o.courier_id
WHERE o.id >= 14 ORDER BY o.id;
SELECT r.name FROM restaurant r LEFT JOIN customer_order o ON o.restaurant_id = r.id WHERE o.id IS NULL;

-- slide 25
\echo '--- Q10 the ON / WHERE trap'
SELECT count(*) AS filter_in_where
FROM customer_order o LEFT JOIN courier k ON k.id = o.courier_id WHERE k.vehicle = 'bike';
SELECT count(*) AS filter_in_on
FROM customer_order o LEFT JOIN courier k ON k.id = o.courier_id AND k.vehicle = 'bike';

-- slide 26
\echo '--- Q11 self join'
SELECT c.full_name, r.full_name AS referred_by
FROM customer c LEFT JOIN customer r ON r.id = c.referred_by_id ORDER BY c.id;

-- slide 27
\echo '--- Q12 set operations'
SELECT city FROM restaurant UNION SELECT city FROM address ORDER BY city;
SELECT city FROM address EXCEPT SELECT city FROM restaurant;

-- slide 19
\echo '--- Q13 CASE'
SELECT name, price,
       CASE WHEN price < 100 THEN 'budget' WHEN price < 300 THEN 'standard' ELSE 'premium' END AS band
FROM menu_item WHERE restaurant_id IN (1, 4) ORDER BY price;

```