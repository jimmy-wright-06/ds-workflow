```sql
-- =============================================================================
-- Lecture 11 · Programming the database: constraints, functions, procedures, triggers
-- File:   11-sql-programming-slides-zdravevski-examples.sql
-- Slides: 11-sql-programming-slides-zdravevski-en.pdf (English) and 11-sql-programming-slides-zdravevski-mk.pdf (Macedonian);
--         both have the same slide numbers. "(slide N)" and "-- slide N" below point to them.
--
-- Run first, once (the script comes with Lecture 1):
--   createdb finkieats
--   psql -d finkieats -f 01-er-model-slides-zdravevski-finkieats.sql
-- Then:
--   psql -d finkieats -f 11-sql-programming-slides-zdravevski-examples.sql
--
-- One transaction, rolled back at the end. Errors are intentional.
-- =============================================================================
\pset footer off
SET timezone = 'Europe/Skopje';
BEGIN;

-- slide 5
\echo '--- 1 a rule that CHECK cannot express: no overlapping shifts per courier (exclusion constraint)'
CREATE EXTENSION IF NOT EXISTS btree_gist;
CREATE TABLE courier_shift (
    courier_id bigint    NOT NULL REFERENCES courier (id),
    during     tstzrange NOT NULL,
    CONSTRAINT courier_shift_no_overlap EXCLUDE USING gist (courier_id WITH =, during WITH &&)
);
INSERT INTO courier_shift VALUES (1, '[2026-10-09 08:00, 2026-10-09 16:00)');
INSERT INTO courier_shift VALUES (2, '[2026-10-09 12:00, 2026-10-09 20:00)');     -- another courier: fine
SAVEPOINT s;
INSERT INTO courier_shift VALUES (1, '[2026-10-09 15:00, 2026-10-09 23:00)');     -- overlaps 15:00-16:00
ROLLBACK TO s;

-- slide 7
\echo '--- 2 an SQL function'
CREATE FUNCTION order_total(p_order_id bigint) RETURNS numeric
LANGUAGE sql STABLE AS $$
    SELECT sum(oi.quantity * oi.unit_price) + o.delivery_fee + o.tip
    FROM customer_order o JOIN order_item oi ON oi.customer_order_id = o.id
    WHERE o.id = p_order_id
    GROUP BY o.id;
$$;
SELECT id, status, order_total(id) AS total FROM customer_order WHERE id IN (3, 7, 15);

-- slides 8-9
\echo '--- 3 a PL/pgSQL function: place a complete order atomically'
CREATE FUNCTION place_order(p_customer bigint, p_restaurant bigint, p_address bigint,
                            p_method text, p_items jsonb)        -- [{"menu_item_id": 5, "quantity": 2}, ...]
RETURNS bigint
LANGUAGE plpgsql AS $$
DECLARE
    v_order_id bigint;
    v_item     record;
    v_price    numeric;
    v_total    numeric := 0;
BEGIN
    IF jsonb_array_length(p_items) = 0 THEN
        RAISE EXCEPTION 'an order needs at least one item';
    END IF;

    INSERT INTO customer_order (customer_id, restaurant_id, address_id)
    VALUES (p_customer, p_restaurant, p_address)
    RETURNING id INTO v_order_id;

    FOR v_item IN SELECT * FROM jsonb_to_recordset(p_items) AS x(menu_item_id bigint, quantity int)
    LOOP
        SELECT price INTO v_price FROM menu_item
        WHERE id = v_item.menu_item_id AND restaurant_id = p_restaurant AND is_available;
        IF NOT FOUND THEN
            RAISE EXCEPTION 'menu item % is not available at restaurant %', v_item.menu_item_id, p_restaurant
                  USING ERRCODE = 'check_violation';
        END IF;
        INSERT INTO order_item (customer_order_id, menu_item_id, quantity, unit_price)
        VALUES (v_order_id, v_item.menu_item_id, v_item.quantity, v_price);
        v_total := v_total + v_item.quantity * v_price;
    END LOOP;

    INSERT INTO payment (customer_order_id, method, amount)
    SELECT v_order_id, p_method, v_total + delivery_fee + tip FROM customer_order WHERE id = v_order_id;

    RETURN v_order_id;
END;
$$;

SELECT place_order(2, 2, 3, 'card', '[{"menu_item_id": 5, "quantity": 2}, {"menu_item_id": 9, "quantity": 1}]') AS new_order_id;
SELECT o.id, o.status, oi.menu_item_id, oi.quantity, oi.unit_price, p.amount
FROM customer_order o JOIN order_item oi ON oi.customer_order_id = o.id JOIN payment p ON p.customer_order_id = o.id
WHERE o.id = (SELECT max(id) FROM customer_order);
SAVEPOINT s;
SELECT place_order(2, 2, 3, 'card', '[{"menu_item_id": 5, "quantity": 1}, {"menu_item_id": 10, "quantity": 1}]');
ROLLBACK TO s;
SELECT count(*) AS orders_after_failed_call FROM customer_order;       -- the half-built order is gone

-- slide 10
\echo '--- 4 a procedure (CALL)'
CREATE PROCEDURE cancel_order(p_order_id bigint)
LANGUAGE plpgsql AS $$
BEGIN
    UPDATE customer_order SET status = 'cancelled'
    WHERE id = p_order_id AND status IN ('placed', 'preparing');
    IF NOT FOUND THEN
        RAISE EXCEPTION 'order % cannot be cancelled', p_order_id;
    END IF;
    UPDATE payment SET status = 'refunded' WHERE customer_order_id = p_order_id AND status = 'captured';
END;
$$;
CALL cancel_order(17);
SELECT id, status FROM customer_order WHERE id = 17;
SAVEPOINT s;
CALL cancel_order(1);
ROLLBACK TO s;

-- slide 14
\echo '--- 5 trigger: audit every status change'
CREATE TABLE order_status_log (
    customer_order_id   bigint      NOT NULL,
    old_status text,
    new_status text        NOT NULL,
    changed_at timestamptz NOT NULL DEFAULT now(),
    changed_by text        NOT NULL DEFAULT current_user
);
CREATE FUNCTION log_status_change() RETURNS trigger
LANGUAGE plpgsql AS $$
BEGIN
    INSERT INTO order_status_log (customer_order_id, old_status, new_status)
    VALUES (NEW.id, OLD.status, NEW.status);
    RETURN NULL;                       -- result is ignored for AFTER triggers
END;
$$;
CREATE TRIGGER customer_order_status_audit
    AFTER UPDATE OF status ON customer_order
    FOR EACH ROW WHEN (OLD.status IS DISTINCT FROM NEW.status)
    EXECUTE FUNCTION log_status_change();

UPDATE customer_order SET status = 'preparing'  WHERE id = 15;
UPDATE customer_order SET status = 'on_the_way', courier_id = 4 WHERE id = 15;
UPDATE customer_order SET tip = 20 WHERE id = 15;                   -- status unchanged: not logged
SELECT customer_order_id, old_status, new_status, changed_by FROM order_status_log;

-- slide 15
\echo '--- 6 trigger: enforce the order lifecycle (BEFORE, can reject)'
CREATE FUNCTION check_status_transition() RETURNS trigger
LANGUAGE plpgsql AS $$
BEGIN
    IF NOT (OLD.status, NEW.status) IN (
            ('placed', 'preparing'), ('placed', 'cancelled'),
            ('preparing', 'on_the_way'), ('preparing', 'cancelled'),
            ('on_the_way', 'delivered')) THEN
        RAISE EXCEPTION 'illegal status change: % -> %', OLD.status, NEW.status
              USING ERRCODE = 'check_violation';
    END IF;
    IF NEW.status = 'delivered' THEN
        NEW.delivered_at := now();     -- a BEFORE trigger may change the row
    END IF;
    RETURN NEW;
END;
$$;
CREATE TRIGGER customer_order_lifecycle
    BEFORE UPDATE OF status ON customer_order
    FOR EACH ROW WHEN (OLD.status IS DISTINCT FROM NEW.status)
    EXECUTE FUNCTION check_status_transition();

UPDATE customer_order SET status = 'delivered' WHERE id = 16 RETURNING id, status, delivered_at IS NOT NULL AS has_time;
SAVEPOINT s;
UPDATE customer_order SET status = 'preparing' WHERE id = 1;
ROLLBACK TO s;

-- slide 16
\echo '--- 7 trigger: keep derived data correct'
ALTER TABLE restaurant ADD COLUMN rating_avg numeric(3,2), ADD COLUMN rating_count integer NOT NULL DEFAULT 0;
CREATE FUNCTION refresh_restaurant_rating() RETURNS trigger
LANGUAGE plpgsql AS $$
DECLARE
    v_restaurant bigint;
BEGIN
    SELECT restaurant_id INTO v_restaurant FROM customer_order
    WHERE id = coalesce(NEW.customer_order_id, OLD.customer_order_id);
    UPDATE restaurant r
    SET (rating_avg, rating_count) = (
        SELECT round(avg(v.rating), 2), count(*)
        FROM review v JOIN customer_order o ON o.id = v.customer_order_id
        WHERE o.restaurant_id = r.id)
    WHERE r.id = v_restaurant;
    RETURN NULL;
END;
$$;
CREATE TRIGGER review_rating_sync
    AFTER INSERT OR UPDATE OF rating OR DELETE ON review
    FOR EACH ROW EXECUTE FUNCTION refresh_restaurant_rating();

INSERT INTO review (customer_order_id, rating, comment) VALUES (10, 5, 'Great bowl');
SELECT name, rating_avg, rating_count FROM restaurant WHERE id = 5;
UPDATE review SET rating = 1 WHERE customer_order_id = 10;
SELECT name, rating_avg, rating_count FROM restaurant WHERE id = 5;

-- slide 22
\echo '--- 8 SQL injection, demonstrated inside the database'
CREATE FUNCTION count_customers_unsafe(p_email text) RETURNS bigint
LANGUAGE plpgsql AS $$
DECLARE n bigint;
BEGIN
    EXECUTE 'SELECT count(*) FROM customer WHERE email = ''' || p_email || '''' INTO n;   -- string concatenation
    RETURN n;
END;
$$;
CREATE FUNCTION count_customers_safe(p_email text) RETURNS bigint
LANGUAGE plpgsql AS $$
DECLARE n bigint;
BEGIN
    EXECUTE 'SELECT count(*) FROM customer WHERE email = $1' INTO n USING p_email;        -- parameter
    RETURN n;
END;
$$;
SELECT count_customers_unsafe('ana@finki.example') AS honest_input,
       count_customers_unsafe($$x' OR '1'='1$$)     AS injected,
       count_customers_safe($$x' OR '1'='1$$)       AS injected_but_safe;

-- slide 23
\echo '--- 9 prepared statements: parse once, run many times, parameters never become SQL'
PREPARE orders_of(text) AS
    SELECT o.id, o.status FROM customer_order o JOIN customer c ON c.id = o.customer_id
    WHERE c.email = $1 ORDER BY o.id LIMIT 3;
EXECUTE orders_of('bojan@finki.example');
EXECUTE orders_of($$x' OR '1'='1$$);
DEALLOCATE orders_of;

-- slide 23
\echo '--- 10 dynamic SQL done right: identifiers with %I, values with USING'
CREATE FUNCTION count_rows(p_table text, p_min_id bigint) RETURNS bigint
LANGUAGE plpgsql AS $$
DECLARE n bigint;
BEGIN
    EXECUTE format('SELECT count(*) FROM %I WHERE id >= $1', p_table) INTO n USING p_min_id;
    RETURN n;
END;
$$;
SELECT count_rows('customer', 5) AS customers_from_5, count_rows('menu_item', 20) AS items_from_20;

ROLLBACK;
```