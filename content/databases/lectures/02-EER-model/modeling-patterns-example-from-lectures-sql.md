# Modeling Patterns - SQL Examples
```sql
-- =============================================================================
-- Lecture 2 · Enhanced ER and modeling patterns
-- File:   02-eer-modeling-patterns-slides-zdravevski-examples.sql
-- Slides: 02-eer-modeling-patterns-slides-zdravevski-en.pdf (English) and 02-eer-modeling-patterns-slides-zdravevski-mk.pdf (Macedonian);
--         both have the same slide numbers. "(slide N)" and "-- slide N" below point to them.
--
-- Run first, once (the script comes with Lecture 1):
--   createdb finkieats
--   psql -d finkieats -f 01-er-model-slides-zdravevski-finkieats.sql
-- Then:
--   psql -d finkieats -f 02-eer-modeling-patterns-slides-zdravevski-examples.sql
--
-- Everything happens inside one transaction that is rolled back: the database is left unchanged.
-- =============================================================================
\set ON_ERROR_STOP on
SET timezone = 'Europe/Skopje';
BEGIN;

-- ---------------------------------------------------------------------------
-- Pattern: history of a changing attribute (price) with a range type   (slide 40)
-- ---------------------------------------------------------------------------
CREATE EXTENSION IF NOT EXISTS btree_gist;       -- lets "=" take part in an exclusion constraint

CREATE TABLE menu_item_price (
    menu_item_id bigint       NOT NULL REFERENCES menu_item (id),
    valid        daterange    NOT NULL,           -- [from, to)
    price        numeric(8,2) NOT NULL CHECK (price > 0),
    EXCLUDE USING gist (menu_item_id WITH =, valid WITH &&)   -- no overlapping periods per item
);

INSERT INTO menu_item_price VALUES
    (5, '[2025-01-01,2026-03-01)', 250),
    (5, '[2026-03-01,2026-09-01)', 270),
    (5, '[2026-09-01,)',           280);

-- What did Kebapi (10) cost on a given day?
SELECT m.name, p.price, p.valid
FROM menu_item_price p JOIN menu_item m ON m.id = p.menu_item_id
WHERE p.valid @> DATE '2026-05-17';

-- The constraint rejects an overlapping period
SAVEPOINT s1;
\set ON_ERROR_STOP off
INSERT INTO menu_item_price VALUES (5, '[2026-08-15,2026-10-01)', 300);
\set ON_ERROR_STOP on
ROLLBACK TO s1;

-- ---------------------------------------------------------------------------
-- Pattern: status as a lifecycle + event history   (slides 41-43)
-- ---------------------------------------------------------------------------
CREATE TABLE order_status_event (
    customer_order_id   bigint      NOT NULL REFERENCES customer_order (id) ON DELETE CASCADE,
    status     text        NOT NULL,
    changed_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (customer_order_id, changed_at)
);

INSERT INTO order_status_event VALUES
    (16, 'placed',     '2026-10-07 19:55'),
    (16, 'preparing',  '2026-10-07 19:58'),
    (16, 'on_the_way', '2026-10-07 20:21');

SELECT status, changed_at::time AS at,
       changed_at - lag(changed_at) OVER (ORDER BY changed_at) AS time_in_previous
FROM order_status_event WHERE customer_order_id = 16 ORDER BY changed_at;

-- Alternative (b): the statuses are rows of a lookup table, and each event references one   (slides 42, 43 and 46)
CREATE TABLE order_status_type (
    code     text    PRIMARY KEY,
    label    text    NOT NULL,
    is_final boolean NOT NULL
);
INSERT INTO order_status_type VALUES
    ('placed',     'Placed',         false),
    ('preparing',  'Being prepared', false),
    ('on_the_way', 'On the way',     false),
    ('delivered',  'Delivered',      true),
    ('cancelled',  'Cancelled',      true);
ALTER TABLE order_status_event
    ADD CONSTRAINT order_status_event_status_fk FOREIGN KEY (status) REFERENCES order_status_type (code);

SAVEPOINT s_status;
\set ON_ERROR_STOP off
INSERT INTO order_status_event VALUES (16, 'deliverd', '2026-10-07 20:40');   -- typo: rejected by the foreign key
\set ON_ERROR_STOP on
ROLLBACK TO s_status;
INSERT INTO order_status_event VALUES (16, 'delivered', '2026-10-07 20:40');

SELECT e.changed_at::time AS at, t.label, t.is_final
FROM order_status_event e JOIN order_status_type t ON t.code = e.status
WHERE e.customer_order_id = 16 ORDER BY e.changed_at;

-- ---------------------------------------------------------------------------
-- Pattern: hierarchy as an adjacency list (self-reference)   (slides 44-45)
-- ---------------------------------------------------------------------------
CREATE TABLE category (
    id        bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    name      text   NOT NULL,
    parent_id bigint REFERENCES category (id)
);
INSERT INTO category (name, parent_id) VALUES
    ('Menu', NULL), ('Food', 1), ('Drinks', 1), ('Grill', 2), ('Pizza', 2), ('Vegan', 2),
    ('Soft drinks', 3), ('Coffee', 3), ('Kebapi', 4);

WITH RECURSIVE tree AS (
    SELECT id, name, 0 AS depth, name AS path FROM category WHERE parent_id IS NULL
    UNION ALL
    SELECT c.id, c.name, t.depth + 1, t.path || ' > ' || c.name
    FROM category c JOIN tree t ON c.parent_id = t.id
)
SELECT repeat('   ', depth) || name AS category, path FROM tree ORDER BY path;

-- ---------------------------------------------------------------------------
-- Anti-pattern: polymorphic association  ->  fix: exclusive arc   (slides 47-49)
-- ---------------------------------------------------------------------------
CREATE TABLE comment_bad (
    id          bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    body        text   NOT NULL,
    target_type text   NOT NULL,      -- 'restaurant' | 'menu_item' | 'courier'
    target_id   bigint NOT NULL       -- no FOREIGN KEY is possible here!
);
INSERT INTO comment_bad (body, target_type, target_id) VALUES ('Great!', 'restaurant', 999);  -- accepted

CREATE TABLE comment (
    id            bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    body          text   NOT NULL,
    restaurant_id bigint REFERENCES restaurant (id),
    menu_item_id  bigint REFERENCES menu_item (id),
    courier_id    bigint REFERENCES courier (id),
    CONSTRAINT comment_exactly_one_target
        CHECK (num_nonnulls(restaurant_id, menu_item_id, courier_id) = 1)
);
INSERT INTO comment (body, restaurant_id) VALUES ('Great!', 2);
SAVEPOINT s2;
\set ON_ERROR_STOP off
INSERT INTO comment (body, restaurant_id) VALUES ('Great!', 999);
ROLLBACK TO s2;
INSERT INTO comment (body, restaurant_id, courier_id) VALUES ('Which one?', 2, 1);
\set ON_ERROR_STOP on
ROLLBACK TO s2;

-- ---------------------------------------------------------------------------
-- Anti-pattern: EAV  ->  alternative: a JSONB column for sparse attributes   (slide 50)
-- ---------------------------------------------------------------------------
CREATE TABLE item_attribute (              -- entity-attribute-value: avoid
    menu_item_id bigint REFERENCES menu_item (id),
    attr_name    text,
    attr_value   text,                     -- everything is text, nothing is checked
    PRIMARY KEY (menu_item_id, attr_name)
);

ALTER TABLE menu_item ADD COLUMN attrs jsonb NOT NULL DEFAULT '{}';
UPDATE menu_item SET attrs = '{"spicy": true,  "allergens": ["gluten"]}'         WHERE id = 5;
UPDATE menu_item SET attrs = '{"spicy": false, "allergens": ["gluten", "milk"]}' WHERE id = 10;
UPDATE menu_item SET attrs = '{"allergens": ["fish", "soy"], "pieces": 8}'      WHERE id = 16;

SELECT name, attrs -> 'allergens' AS allergens, attrs ->> 'spicy' AS spicy
FROM menu_item
WHERE attrs @> '{"allergens": ["gluten"]}';
SELECT name, attrs ->> 'pieces' AS pieces FROM menu_item WHERE attrs ? 'pieces';

-- ---------------------------------------------------------------------------
-- Money is never a float   (slide 52)
-- ---------------------------------------------------------------------------
SELECT 0.1::float8  + 0.2::float8  = 0.3::float8  AS float_equal,
       0.1::numeric + 0.2::numeric = 0.3::numeric AS numeric_equal;

-- ---------------------------------------------------------------------------
-- Fixed lists of values: CHECK, enum type or lookup table   (slide 46)
-- ---------------------------------------------------------------------------
CREATE TYPE vehicle_type AS ENUM ('bike', 'scooter', 'car');
-- lookup table: order_status_type, created in the status-history section above
SELECT * FROM order_status_type;

ROLLBACK;

```