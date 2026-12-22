```sql
-- =============================================================================
-- FinkiEats at scale: synthetic data for Lecture 7 (storage and indexes)
-- File:   07-storage-indexes-slides-zdravevski-finkieats-big.sql
-- Slides: 07-storage-indexes-slides-zdravevski-en.pdf / -mk.pdf: measurements on slides 2, 8, 22-31
--
-- Run, in this order:
--   createdb finkieats_big
--   psql -d finkieats_big -f 01-er-model-slides-zdravevski-finkieats.sql   (Lecture 1: tables)
--   psql -d finkieats_big -f 07-storage-indexes-slides-zdravevski-finkieats-big.sql   (about half a minute)
--   psql -d finkieats_big -f 07-storage-indexes-slides-zdravevski-examples.sql
--
-- Deterministic (setseed), so plans and row counts match the slides;
-- timings will of course differ on your machine.
-- =============================================================================
\set ON_ERROR_STOP on
SET client_min_messages = warning;
SET timezone = 'Europe/Skopje';
\set n_customers   20000
\set n_restaurants 300
\set n_couriers    200
\set n_orders      500000

BEGIN;
TRUNCATE review, payment, order_item, customer_order, wallet, courier, menu_item, restaurant, address, customer
    RESTART IDENTITY CASCADE;
SELECT setseed(0.42);

INSERT INTO customer (email, full_name, phone, created_at)
SELECT 'user' || g || '@finki.example',
       (ARRAY['Ana','Bojan','Elena','Marko','Sara','Darko','Ivana','Filip','Maja','Stefan','Teodora','Nikola'])[1 + g % 12]
       || ' ' ||
       (ARRAY['Petrov','Stojanov','Iliev','Dimitrov','Nikolov','Trajkov','Kostov','Angelov','Ristov','Jovanov','Mitrev','Popov'])[1 + (g / 12) % 12]
       || CASE WHEN g % 2 = 0 THEN 'a' ELSE '' END || ' ' || g,
       CASE WHEN g % 10 = 0 THEN NULL ELSE '07' || (g % 9) || ' ' || lpad((g * 7919 % 1000000)::text, 6, '0') END,
       timestamptz '2024-10-01' + (g::float / :n_customers) * interval '700 days'
FROM generate_series(1, :n_customers) g;

UPDATE customer SET referred_by_id = 1 + (id * 31) % (id - 1) WHERE id > 1 AND id % 3 = 0;

INSERT INTO address (customer_id, label, street, city)
SELECT g, 'home', 'Ulica ' || (g % 400) || ' br. ' || (1 + g % 90),
       (ARRAY['Skopje','Skopje','Skopje','Skopje','Bitola','Ohrid','Tetovo','Kumanovo','Prilep','Strumica'])[1 + g % 10]
FROM generate_series(1, :n_customers) g;

INSERT INTO restaurant (name, cuisine, city, commission_pct, opened_on)
SELECT 'Restaurant ' || g,
       (ARRAY['grill','pizza','bakery','sushi','vegan','fish','burger','asian'])[1 + g % 8],
       (ARRAY['Skopje','Skopje','Skopje','Skopje','Bitola','Ohrid','Tetovo','Kumanovo','Prilep','Strumica'])[1 + g % 10],
       10 + g % 10, date '2015-01-01' + g * 11
FROM generate_series(1, :n_restaurants) g;

-- 20 items per restaurant: ids (r-1)*20 + 1 .. r*20
INSERT INTO menu_item (restaurant_id, name, category, price, is_vegetarian)
SELECT r, 'Item ' || i,
       (ARRAY['main','main','main','side','drink','dessert'])[1 + i % 6],
       40 + ((r * 37 + i * 53) % 60) * 10, (r + i) % 3 = 0
FROM generate_series(1, :n_restaurants) r, generate_series(1, 20) i
ORDER BY r, i;

INSERT INTO courier (full_name, phone, vehicle, hired_on)
SELECT 'Courier ' || g, '070 9' || lpad(g::text, 5, '0'),
       (ARRAY['bike','scooter','car'])[1 + g % 3], date '2023-01-01' + g * 5
FROM generate_series(1, :n_couriers) g;

-- Orders arrive in time order (like a real system); a few customers and restaurants are much more active.
INSERT INTO customer_order (customer_id, restaurant_id, address_id, courier_id, status, placed_at, delivered_at, delivery_fee, tip)
SELECT c, r, c,
       CASE WHEN st IN ('placed', 'preparing') OR (st = 'cancelled' AND g % 2 = 0) THEN NULL ELSE 1 + g % :n_couriers END,
       st, ts,
       CASE WHEN st = 'delivered' THEN ts + (15 + g % 45) * interval '1 minute' END,
       (ARRAY[40, 60, 60, 80])[1 + g % 4],
       CASE WHEN g % 5 = 0 THEN (1 + g % 10) * 10 ELSE 0 END
FROM (
    SELECT g,
           1 + floor(power(random(), 2) * :n_customers)::int   AS c,     -- skewed: low ids order more
           1 + floor(power(random(), 1.5) * :n_restaurants)::int AS r,
           timestamptz '2024-10-07 08:00' + (g::float / :n_orders) * interval '730 days' AS ts,
           CASE WHEN g > :n_orders - 60  THEN 'placed'
                WHEN g > :n_orders - 150 THEN 'preparing'
                WHEN g > :n_orders - 300 THEN 'on_the_way'
                WHEN g % 25 = 0          THEN 'cancelled'
                ELSE 'delivered' END AS st
    FROM generate_series(1, :n_orders) g
) s;

-- 1 to 4 distinct items of the order's restaurant per order
INSERT INTO order_item (customer_order_id, menu_item_id, quantity, unit_price)
SELECT o.id, m.id, 1 + (o.id + j) % 3, m.price
FROM customer_order o
CROSS JOIN LATERAL generate_series(0, o.id % 4) j
JOIN menu_item m ON m.id = (o.restaurant_id - 1) * 20 + 1 + ((o.id + j * 7) % 20);

INSERT INTO payment (customer_order_id, method, amount, status, paid_at)
SELECT o.id, (ARRAY['card', 'card', 'card', 'cash', 'wallet'])[1 + o.id % 5],
       t.items + o.delivery_fee + o.tip,
       CASE o.status WHEN 'cancelled' THEN 'refunded' WHEN 'placed' THEN 'pending' ELSE 'captured' END,
       CASE WHEN o.status <> 'placed' THEN o.placed_at END
FROM customer_order o
JOIN (SELECT customer_order_id, sum(quantity * unit_price) AS items FROM order_item GROUP BY customer_order_id) t ON t.customer_order_id = o.id;

INSERT INTO review (customer_order_id, rating, comment, created_at)
SELECT id, 1 + (id * 7 % 5), CASE WHEN id % 4 = 0 THEN 'Comment ' || id END, delivered_at + interval '1 hour'
FROM customer_order WHERE status = 'delivered' AND id % 3 = 0;

INSERT INTO wallet (customer_id, balance)
SELECT id, (id % 50) * 100 FROM customer WHERE id % 2 = 0;

COMMIT;
VACUUM (ANALYZE);

SELECT relname AS table, reltuples::bigint AS rows, pg_size_pretty(pg_total_relation_size(oid)) AS total_size
FROM pg_class WHERE relkind = 'r' AND relnamespace = 'public'::regnamespace ORDER BY reltuples DESC;
```