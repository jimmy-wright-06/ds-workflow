# ER Model - Company
```sql
-- =============================================================================
-- COMPANY: the textbook example (Elmasri & Navathe, Fig. 3.2 / 3.6): tables and sample data
-- File:   01-er-model-slides-zdravevski-company.sql
--
-- Discussed in:
--   Lecture 1 (01-er-model-slides-zdravevski-en/-mk.pdf): requirements slide 16, entity types slides 18-20,
--             relationships slides 32-54, complete ER diagram slides 56-61;
--             all columns: 01-er-model-slides-zdravevski-company-diagram.pdf
--   Lecture 2 (02-eer-modeling-patterns-slides-zdravevski-en/-mk.pdf): specializations of EMPLOYEE slides 17-19,
--             Job_type slides 24-25
--   Lecture 3 (03-relational-model-slides-zdravevski-en/-mk.pdf): mapping COMPANY step by step slides 41-51;
--             this script is the traditional result (slide 50); the recommended one (surrogate ids,
--             descriptive names, ssn only UNIQUE) is in 03-relational-model-slides-zdravevski-examples.sql
--
-- Run (safe to re-run: the script drops and recreates everything):
--   createdb company && psql -d company -f 01-er-model-slides-zdravevski-company.sql
-- =============================================================================
\set ON_ERROR_STOP on
SET client_min_messages = warning;
BEGIN;
DROP TABLE IF EXISTS dependent, works_on, project, dept_locations, department, employee CASCADE;

-- employee: Lecture 1: slides 16, 19-20, 23-24, 32-34 (WORKS_FOR), 38-40 (MANAGES), 48-50 (SUPERVISION)
CREATE TABLE employee (
    fname     text          NOT NULL,
    minit     char(1),
    lname     text          NOT NULL,
    ssn       char(9)       PRIMARY KEY,
    bdate     date,
    address   text,
    sex       char(1)       CHECK (sex IN ('M', 'F')),
    salary    numeric(10,2) CHECK (salary >= 0),
    super_ssn char(9)       REFERENCES employee (ssn),          -- recursive 1:N  SUPERVISION
    dno       integer       NOT NULL                             -- N:1  WORKS_FOR (FK added below)
);

-- department: Lecture 1: slides 32-34, 38-40
CREATE TABLE department (
    dname          text    NOT NULL UNIQUE,
    dnumber        integer PRIMARY KEY,
    mgr_ssn        char(9) NOT NULL UNIQUE REFERENCES employee (ssn),   -- 1:1  MANAGES
    mgr_start_date date
);
ALTER TABLE employee ADD CONSTRAINT employee_dno_fk
    FOREIGN KEY (dno) REFERENCES department (dnumber) DEFERRABLE INITIALLY DEFERRED;

-- dept_locations: Lecture 1: slides 57-59 (the multivalued Locations)
CREATE TABLE dept_locations (                                    -- multivalued attribute Locations
    dnumber   integer NOT NULL REFERENCES department (dnumber) ON DELETE CASCADE,
    dlocation text    NOT NULL,
    PRIMARY KEY (dnumber, dlocation)
);

-- project: Lecture 1: slides 45-46
CREATE TABLE project (
    pname     text    NOT NULL UNIQUE,
    pnumber   integer PRIMARY KEY,
    plocation text,
    dnum      integer NOT NULL REFERENCES department (dnumber)   -- 1:N  CONTROLS
);

-- works_on: Lecture 1: slides 43-46 (M:N with an attribute)
CREATE TABLE works_on (                                          -- M:N  WORKS_ON with attribute Hours
    essn  char(9) NOT NULL REFERENCES employee (ssn),
    pno   integer NOT NULL REFERENCES project (pnumber),
    hours numeric(3,1),
    PRIMARY KEY (essn, pno)
);

-- dependent: Lecture 1: slides 53-54 (weak entity)
CREATE TABLE dependent (                                         -- weak entity, owner EMPLOYEE
    essn           char(9) NOT NULL REFERENCES employee (ssn) ON DELETE CASCADE,
    dependent_name text    NOT NULL,
    sex            char(1),
    bdate          date,
    relationship   text,
    PRIMARY KEY (essn, dependent_name)
);

INSERT INTO employee (fname, minit, lname, ssn, bdate, address, sex, salary, super_ssn, dno) VALUES
    ('James',    'E', 'Borg',    '888665555', '1937-11-10', '450 Stone, Houston, TX',   'M', 55000, NULL,        1),
    ('Franklin', 'T', 'Wong',    '333445555', '1955-12-08', '638 Voss, Houston, TX',    'M', 40000, '888665555', 5),
    ('Jennifer', 'S', 'Wallace', '987654321', '1941-06-20', '291 Berry, Bellaire, TX',  'F', 43000, '888665555', 4),
    ('John',     'B', 'Smith',   '123456789', '1965-01-09', '731 Fondren, Houston, TX', 'M', 30000, '333445555', 5),
    ('Ramesh',   'K', 'Narayan', '666884444', '1962-09-15', '975 Fire Oak, Humble, TX', 'M', 38000, '333445555', 5),
    ('Joyce',    'A', 'English', '453453453', '1972-07-31', '5631 Rice, Houston, TX',   'F', 25000, '333445555', 5),
    ('Alicia',   'J', 'Zelaya',  '999887777', '1968-01-19', '3321 Castle, Spring, TX',  'F', 25000, '987654321', 4),
    ('Ahmad',    'V', 'Jabbar',  '987987987', '1969-03-29', '980 Dallas, Houston, TX',  'M', 25000, '987654321', 4);

INSERT INTO department (dname, dnumber, mgr_ssn, mgr_start_date) VALUES
    ('Research',       5, '333445555', '1988-05-22'),
    ('Administration', 4, '987654321', '1995-01-01'),
    ('Headquarters',   1, '888665555', '1981-06-19');

INSERT INTO dept_locations VALUES (1, 'Houston'), (4, 'Stafford'), (5, 'Bellaire'), (5, 'Sugarland'), (5, 'Houston');

INSERT INTO project (pname, pnumber, plocation, dnum) VALUES
    ('ProductX', 1, 'Bellaire', 5), ('ProductY', 2, 'Sugarland', 5), ('ProductZ', 3, 'Houston', 5),
    ('Computerization', 10, 'Stafford', 4), ('Reorganization', 20, 'Houston', 1), ('Newbenefits', 30, 'Stafford', 4);

INSERT INTO works_on (essn, pno, hours) VALUES
    ('123456789', 1, 32.5), ('123456789', 2, 7.5), ('666884444', 3, 40.0), ('453453453', 1, 20.0),
    ('453453453', 2, 20.0), ('333445555', 2, 10.0), ('333445555', 3, 10.0), ('333445555', 10, 10.0),
    ('333445555', 20, 10.0), ('999887777', 30, 30.0), ('999887777', 10, 10.0), ('987987987', 10, 35.0),
    ('987987987', 30, 5.0), ('987654321', 30, 20.0), ('987654321', 20, 15.0), ('888665555', 20, NULL);

INSERT INTO dependent (essn, dependent_name, sex, bdate, relationship) VALUES
    ('333445555', 'Alice', 'F', '1986-04-05', 'Daughter'), ('333445555', 'Theodore', 'M', '1983-10-25', 'Son'),
    ('333445555', 'Joy', 'F', '1958-05-03', 'Spouse'), ('987654321', 'Abner', 'M', '1942-02-28', 'Spouse'),
    ('123456789', 'Michael', 'M', '1988-01-04', 'Son'), ('123456789', 'Alice', 'F', '1988-12-30', 'Daughter'),
    ('123456789', 'Elizabeth', 'F', '1967-05-05', 'Spouse');
COMMIT;
ANALYZE;
```

# ER Model - FinkiEats

```sql
-- =============================================================================
-- FinkiEats: the running example of the Databases course (FINKI, UKIM)
-- A small campus food-delivery marketplace: tables and sample data.
-- File:   01-er-model-slides-zdravevski-finkieats.sql
--
-- Discussed in:
--   Lecture 1 (01-er-model-slides-zdravevski-en/-mk.pdf): requirements slide 17, complete model slides 63-64;
--             all columns: 01-er-model-slides-zdravevski-finkieats-diagram.pdf
--   Lecture 3 (03-relational-model-slides-zdravevski-en/-mk.pdf): database diagram slide 9, relational schema slide 10, ER model slide 24,
--             mapping slides 25-31, updates slides 19-21,
--             complete logical schema slide 39
--   Lectures 2 and 4-12: every NN-...-slides-zdravevski-examples.sql runs on this database
--
-- Run (safe to re-run: the script drops and recreates everything):
--   createdb finkieats && psql -d finkieats -f 01-er-model-slides-zdravevski-finkieats.sql
--
-- Tested on PostgreSQL 14 – 18.
-- =============================================================================
\set ON_ERROR_STOP on
SET client_min_messages = warning;
SET timezone = 'Europe/Skopje';

BEGIN;

DROP TABLE IF EXISTS review, payment, order_item, customer_order, wallet,
                     courier, menu_item, restaurant, address, customer CASCADE;

-- ---------------------------------------------------------------- customer   (Lecture 1: slides 17, 23-24, 51-52 (referral); Lecture 3: slide 10)
CREATE TABLE customer (
    id             bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    email          text        NOT NULL,
    full_name      text        NOT NULL,
    phone          text,                                   -- optional
    referred_by_id bigint      CONSTRAINT customer_referred_by_id_fk REFERENCES customer (id) ON DELETE SET NULL,
    created_at     timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT customer_email_uq UNIQUE (email),
    CONSTRAINT customer_referred_by_id_ck CHECK (referred_by_id <> id)
);

-- ----------------------------------------------------------------- address   (Lecture 1: slide 55 (weak entity); Lecture 3: slide 27)
CREATE TABLE address (
    id          bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    customer_id bigint NOT NULL CONSTRAINT address_customer_id_fk REFERENCES customer (id) ON DELETE CASCADE,
    label       text   NOT NULL DEFAULT 'home',
    street      text   NOT NULL,
    city        text   NOT NULL DEFAULT 'Skopje',
    CONSTRAINT address_customer_id_label_uq UNIQUE (customer_id, label)
);

-- -------------------------------------------------------------- restaurant   (Lecture 1: slides 35-36; Lecture 3: slide 26)
CREATE TABLE restaurant (
    id             bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    name           text         NOT NULL,
    cuisine        text         NOT NULL,
    city           text         NOT NULL DEFAULT 'Skopje',
    commission_pct numeric(4,2) NOT NULL DEFAULT 15.00,
    opened_on      date         NOT NULL,
    is_active      boolean      NOT NULL DEFAULT true,
    CONSTRAINT restaurant_name_city_uq UNIQUE (name, city),
    CONSTRAINT restaurant_commission_pct_ck CHECK (commission_pct BETWEEN 0 AND 30)
);

-- --------------------------------------------------------------- menu_item   (Lecture 1: slides 35-36, 47; Lecture 3: slide 29)
CREATE TABLE menu_item (
    id            bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    restaurant_id bigint       NOT NULL CONSTRAINT menu_item_restaurant_id_fk REFERENCES restaurant (id) ON DELETE CASCADE,
    name          text         NOT NULL,
    category      text         NOT NULL DEFAULT 'main',
    price         numeric(8,2) NOT NULL,                   -- MKD
    is_vegetarian boolean      NOT NULL DEFAULT false,
    is_available  boolean      NOT NULL DEFAULT true,
    CONSTRAINT menu_item_restaurant_id_name_uq UNIQUE (restaurant_id, name),
    CONSTRAINT menu_item_price_ck CHECK (price > 0),
    CONSTRAINT menu_item_category_ck CHECK (category IN ('main', 'side', 'drink', 'dessert'))
);

-- ----------------------------------------------------------------- courier   (Lecture 1: slides 63-64; Lecture 3: slide 29)
CREATE TABLE courier (
    id        bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    full_name text NOT NULL,
    phone     text NOT NULL,
    vehicle   text NOT NULL,
    hired_on  date NOT NULL,
    CONSTRAINT courier_phone_uq UNIQUE (phone),
    CONSTRAINT courier_vehicle_ck CHECK (vehicle IN ('bike', 'scooter', 'car'))
);

-- ---------------------------------------------------------- customer_order
-- "order" is a reserved word in SQL, so the table is called customer_order.
-- customer_order: Lecture 1: slides 41-42, 47; Lecture 3: slides 28-30
CREATE TABLE customer_order (
    id            bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    customer_id   bigint       NOT NULL CONSTRAINT customer_order_customer_id_fk REFERENCES customer (id),
    restaurant_id bigint       NOT NULL CONSTRAINT customer_order_restaurant_id_fk REFERENCES restaurant (id),
    address_id    bigint       NOT NULL CONSTRAINT customer_order_address_id_fk REFERENCES address (id),
    courier_id    bigint       CONSTRAINT customer_order_courier_id_fk REFERENCES courier (id),    -- NULL until a courier accepts
    status        text         NOT NULL DEFAULT 'placed',
    placed_at     timestamptz  NOT NULL DEFAULT now(),
    delivered_at  timestamptz,
    delivery_fee  numeric(8,2) NOT NULL DEFAULT 60,
    tip           numeric(8,2) NOT NULL DEFAULT 0,
    CONSTRAINT customer_order_status_ck
        CHECK (status IN ('placed', 'preparing', 'on_the_way', 'delivered', 'cancelled')),
    CONSTRAINT customer_order_delivered_ck
        CHECK ((status = 'delivered') = (delivered_at IS NOT NULL)),
    CONSTRAINT customer_order_times_ck CHECK (delivered_at >= placed_at),
    CONSTRAINT customer_order_money_ck CHECK (delivery_fee >= 0 AND tip >= 0)
);

-- -------------------------------------------------------------- order_item
-- M:N between customer_order and menu_item, with its own attributes.
-- unit_price is copied at order time: the menu price may change later.
-- order_item: Lecture 1: slide 47 (M:N with attributes); Lecture 3: slide 30
CREATE TABLE order_item (
    customer_order_id bigint       NOT NULL CONSTRAINT order_item_customer_order_id_fk REFERENCES customer_order (id) ON DELETE CASCADE,
    menu_item_id      bigint       NOT NULL CONSTRAINT order_item_menu_item_id_fk REFERENCES menu_item (id),
    quantity          integer      NOT NULL DEFAULT 1,
    unit_price        numeric(8,2) NOT NULL,
    PRIMARY KEY (customer_order_id, menu_item_id),
    CONSTRAINT order_item_quantity_ck CHECK (quantity > 0),
    CONSTRAINT order_item_unit_price_ck CHECK (unit_price >= 0)
);

-- ----------------------------------------------------------------- payment
-- 1:1 with customer_order (UNIQUE foreign key).
-- payment: Lecture 1: slides 41-42; Lecture 2: slide 28; Lecture 3: slides 28, 34-35
CREATE TABLE payment (
    id                bigint       GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    customer_order_id bigint       NOT NULL CONSTRAINT payment_customer_order_id_fk REFERENCES customer_order (id) ON DELETE CASCADE,
    method            text         NOT NULL,
    amount            numeric(9,2) NOT NULL,
    status            text         NOT NULL DEFAULT 'pending',
    paid_at           timestamptz,
    CONSTRAINT payment_customer_order_id_uq UNIQUE (customer_order_id),
    CONSTRAINT payment_method_ck CHECK (method IN ('card', 'cash', 'wallet')),
    CONSTRAINT payment_status_ck CHECK (status IN ('pending', 'captured', 'refunded')),
    CONSTRAINT payment_amount_ck CHECK (amount >= 0)
);

-- ------------------------------------------------------------------ review
-- Optional 1:1 with customer_order: the foreign key is also the primary key.
-- review: Lecture 1: slides 41-42; Lecture 3: slide 28
CREATE TABLE review (
    customer_order_id bigint      PRIMARY KEY CONSTRAINT review_customer_order_id_fk REFERENCES customer_order (id) ON DELETE CASCADE,
    rating            smallint    NOT NULL,
    comment           text,
    created_at        timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT review_rating_ck CHECK (rating BETWEEN 1 AND 5)
);

-- ------------------------------------------------------------------ wallet   (Lecture 1: slides 63-64)
CREATE TABLE wallet (
    customer_id bigint PRIMARY KEY CONSTRAINT wallet_customer_id_fk REFERENCES customer (id) ON DELETE CASCADE,
    balance     numeric(9,2) NOT NULL DEFAULT 0,
    CONSTRAINT wallet_balance_ck CHECK (balance >= 0)
);

-- Foreign keys are NOT indexed automatically in PostgreSQL (Lecture 7).
CREATE INDEX address_customer_idx          ON address (customer_id);
CREATE INDEX menu_item_restaurant_idx      ON menu_item (restaurant_id);
CREATE INDEX customer_order_customer_idx   ON customer_order (customer_id);
CREATE INDEX customer_order_restaurant_idx ON customer_order (restaurant_id);
CREATE INDEX order_item_menu_item_idx      ON order_item (menu_item_id);

-- =====================================================================
--  Sample data (explicit ids so that the slides are reproducible)
-- =====================================================================
INSERT INTO customer (id, email, full_name, phone, referred_by_id, created_at)
OVERRIDING SYSTEM VALUE VALUES
    (1, 'ana@finki.example',   'Ana Petrova',    '070 111 222', NULL, '2026-08-20 10:00'),
    (2, 'bojan@finki.example', 'Bojan Stojanov', '071 222 333', 1,    '2026-08-25 18:30'),
    (3, 'elena@finki.example', 'Elena Ilievska', '075 333 444', 2,    '2026-09-01 09:15'),
    (4, 'marko@finki.example', 'Marko Dimitrov', '078 444 555', 1,    '2026-09-03 21:40'),
    (5, 'sara@finki.example',  'Sara Nikolova',  '072 555 666', NULL, '2026-09-10 12:05'),
    (6, 'darko@finki.example', 'Darko Trajkov',  '076 666 777', 3,    '2026-09-20 16:20'),
    (7, 'ivana@finki.example', 'Ivana Kostova',  NULL,          5,    '2026-09-28 11:00'),
    (8, 'filip@finki.example', 'Filip Angelov',  NULL,          NULL, '2026-10-02 08:45');

INSERT INTO address (id, customer_id, label, street, city)
OVERRIDING SYSTEM VALUE VALUES
    (1, 1, 'home', 'Rugjer Boshkovikj 16',       'Skopje'),
    (2, 1, 'dorm', 'Studentski dom Goce Delchev', 'Skopje'),
    (3, 2, 'home', 'Partizanska 12',             'Skopje'),
    (4, 3, 'home', 'Ilindenska 45',              'Skopje'),
    (5, 4, 'home', 'Vodnjanska 7',               'Skopje'),
    (6, 5, 'home', 'Jane Sandanski 80',          'Skopje'),
    (7, 6, 'home', 'Kej 13 Noemvri 3',           'Skopje'),
    (8, 7, 'home', 'Dimitrie Chupovski 9',       'Skopje'),
    (9, 8, 'home', 'Kej Makedonija 5',           'Ohrid');

INSERT INTO restaurant (id, name, cuisine, city, commission_pct, opened_on)
OVERRIDING SYSTEM VALUE VALUES
    (1, 'Burek Zora',    'bakery', 'Skopje', 12.00, '2019-03-01'),
    (2, 'Carsija Grill', 'grill',  'Skopje', 15.00, '2015-06-15'),
    (3, 'Pizza Vardar',  'pizza',  'Skopje', 15.00, '2021-09-10'),
    (4, 'Sushi Kale',    'sushi',  'Skopje', 18.00, '2023-02-01'),
    (5, 'Vegan Vodno',   'vegan',  'Skopje', 14.00, '2024-05-20'),
    (6, 'Ohrid Riba',    'fish',   'Ohrid',  15.00, '2018-07-01');

INSERT INTO menu_item (id, restaurant_id, name, category, price, is_vegetarian, is_available)
OVERRIDING SYSTEM VALUE VALUES
    ( 1, 1, 'Burek so meso',     'main',     90, false, true),
    ( 2, 1, 'Burek so sirenje',  'main',     80, true,  true),
    ( 3, 1, 'Pita so spanak',    'main',     85, true,  true),
    ( 4, 1, 'Jogurt',            'drink',    40, true,  true),
    ( 5, 2, 'Kebapi (10)',       'main',    280, false, true),
    ( 6, 2, 'Pleskavica',        'main',    220, false, true),
    ( 7, 2, 'Tavce gravce',      'main',    180, true,  true),
    ( 8, 2, 'Sopska salata',     'side',    150, true,  true),
    ( 9, 2, 'Ajvar',             'side',     90, true,  true),
    (10, 3, 'Margherita',        'main',    320, true,  true),
    (11, 3, 'Capricciosa',       'main',    390, false, true),
    (12, 3, 'Makedonska',        'main',    420, false, true),
    (13, 3, 'Tiramisu',          'dessert', 180, true,  true),
    (14, 3, 'Coca-Cola 0.5l',    'drink',    80, true,  true),
    (15, 4, 'Salmon nigiri',     'main',    350, false, true),
    (16, 4, 'California roll',   'main',    420, false, true),
    (17, 4, 'Veggie maki',       'main',    300, true,  true),
    (18, 4, 'Miso soup',         'side',    150, true,  true),
    (19, 5, 'Falafel wrap',      'main',    240, true,  true),
    (20, 5, 'Buddha bowl',       'main',    330, true,  true),
    (21, 5, 'Lemonade',          'drink',   110, true,  true),
    (22, 6, 'Pastrmka na skara', 'main',    650, false, true),
    (23, 6, 'Riblja corba',      'side',    200, false, true),
    (24, 4, 'Mochi',             'dessert', 160, true,  false);

INSERT INTO courier (id, full_name, phone, vehicle, hired_on)
OVERRIDING SYSTEM VALUE VALUES
    (1, 'Stefan Jovanov',  '070 900 001', 'bike',    '2024-03-01'),
    (2, 'Maja Ristova',    '070 900 002', 'scooter', '2023-09-15'),
    (3, 'Nikola Popov',    '070 900 003', 'car',     '2025-01-10'),
    (4, 'Teodora Mitreva', '070 900 004', 'bike',    '2026-09-01');

INSERT INTO customer_order
    (id, customer_id, restaurant_id, address_id, courier_id, status, placed_at, delivered_at, delivery_fee, tip)
OVERRIDING SYSTEM VALUE VALUES
    ( 1, 1, 1, 2, 1,    'delivered',  '2026-09-14 08:05', '2026-09-14 08:27', 40,   0),
    ( 2, 2, 3, 3, 2,    'delivered',  '2026-09-14 19:30', '2026-09-14 20:10', 60,  50),
    ( 3, 1, 2, 1, 1,    'delivered',  '2026-09-16 13:00', '2026-09-16 13:35', 60,  20),
    ( 4, 3, 4, 4, 3,    'delivered',  '2026-09-18 20:15', '2026-09-18 21:05', 80, 100),
    ( 5, 4, 1, 5, 1,    'delivered',  '2026-09-21 07:50', '2026-09-21 08:10', 40,   0),
    ( 6, 5, 5, 6, 2,    'delivered',  '2026-09-22 12:30', '2026-09-22 13:00', 60,  30),
    ( 7, 2, 2, 3, 3,    'delivered',  '2026-09-25 20:00', '2026-09-25 20:50', 60,   0),
    ( 8, 1, 3, 1, 2,    'delivered',  '2026-09-28 18:45', '2026-09-28 19:20', 60,  40),
    ( 9, 6, 2, 7, 1,    'delivered',  '2026-10-01 14:10', '2026-10-01 14:50', 60,   0),
    (10, 3, 5, 4, 2,    'delivered',  '2026-10-02 12:05', '2026-10-02 12:40', 60,  20),
    (11, 5, 3, 6, NULL, 'cancelled',  '2026-10-03 21:00', NULL,               60,   0),
    (12, 1, 1, 2, 1,    'delivered',  '2026-10-05 08:00', '2026-10-05 08:20', 40,  10),
    (13, 4, 4, 5, 3,    'delivered',  '2026-10-05 19:40', '2026-10-05 20:35', 80,   0),
    (14, 7, 3, 8, 2,    'delivered',  '2026-10-06 13:15', '2026-10-06 13:55', 60,   0),
    (15, 2, 1, 3, NULL, 'placed',     '2026-10-07 08:10', NULL,               40,   0),
    (16, 6, 4, 7, 3,    'on_the_way', '2026-10-07 19:55', NULL,               80,   0),
    (17, 3, 2, 4, NULL, 'preparing',  '2026-10-07 20:05', NULL,               60,   0),
    (18, 1, 5, 1, 2,    'delivered',  '2026-10-06 12:20', '2026-10-06 12:50', 60,   0),
    (19, 1, 4, 1, 3,    'delivered',  '2026-10-04 20:00', '2026-10-04 20:45', 80,  50);

INSERT INTO order_item (customer_order_id, menu_item_id, quantity, unit_price) VALUES
    ( 1,  1, 2,  90), ( 1,  4, 2,  40),
    ( 2, 11, 1, 390), ( 2, 12, 1, 420), ( 2, 14, 2,  80),
    ( 3,  5, 1, 280), ( 3,  8, 1, 150), ( 3,  9, 1,  90),
    ( 4, 15, 2, 350), ( 4, 16, 1, 420), ( 4, 18, 2, 150),
    ( 5,  2, 1,  80), ( 5,  3, 1,  85), ( 5,  4, 1,  40),
    ( 6, 19, 2, 240), ( 6, 21, 2, 110),
    ( 7,  5, 2, 280), ( 7,  6, 1, 220), ( 7,  8, 2, 150),
    ( 8, 10, 1, 320), ( 8, 13, 1, 180),
    ( 9,  7, 1, 180), ( 9,  8, 1, 150),
    (10, 20, 1, 330), (10, 21, 1, 110),
    (11, 12, 2, 420),
    (12,  1, 1,  90), (12,  2, 1,  80), (12,  4, 2,  40),
    (13, 16, 2, 420), (13, 17, 1, 300),
    (14, 10, 2, 320), (14, 14, 2,  80),
    (15,  1, 3,  90),
    (16, 15, 1, 350), (16, 18, 1, 150),
    (17,  5, 1, 280), (17,  9, 2,  90),
    (18, 19, 1, 240),
    (19, 17, 1, 300), (19, 18, 1, 150);

INSERT INTO payment (id, customer_order_id, method, amount, status, paid_at)
OVERRIDING SYSTEM VALUE VALUES
    ( 1,  1, 'card',    300, 'captured', '2026-09-14 08:05'),
    ( 2,  2, 'card',   1080, 'captured', '2026-09-14 19:30'),
    ( 3,  3, 'wallet',  600, 'captured', '2026-09-16 13:00'),
    ( 4,  4, 'card',   1600, 'captured', '2026-09-18 20:15'),
    ( 5,  5, 'cash',    245, 'captured', '2026-09-21 08:10'),
    ( 6,  6, 'card',    790, 'captured', '2026-09-22 12:30'),
    ( 7,  7, 'cash',   1140, 'captured', '2026-09-25 20:50'),
    ( 8,  8, 'wallet',  600, 'captured', '2026-09-28 18:45'),
    ( 9,  9, 'cash',    390, 'captured', '2026-10-01 14:50'),
    (10, 10, 'card',    520, 'captured', '2026-10-02 12:05'),
    (11, 11, 'card',    900, 'refunded', '2026-10-03 21:00'),
    (12, 12, 'wallet',  300, 'captured', '2026-10-05 08:00'),
    (13, 13, 'card',   1220, 'captured', '2026-10-05 19:40'),
    (14, 14, 'card',    860, 'captured', '2026-10-06 13:15'),
    (15, 15, 'card',    310, 'pending',  NULL),
    (16, 16, 'card',    580, 'captured', '2026-10-07 19:55'),
    (17, 17, 'cash',    520, 'pending',  NULL),
    (18, 18, 'wallet',  300, 'captured', '2026-10-06 12:20'),
    (19, 19, 'card',    580, 'captured', '2026-10-04 20:00');

INSERT INTO review (customer_order_id, rating, comment, created_at) VALUES
    ( 1, 5, 'Hot and fresh!',          '2026-09-14 09:00'),
    ( 2, 4, 'Great pizza, a bit late', '2026-09-14 21:00'),
    ( 3, 5, NULL,                      '2026-09-16 14:30'),
    ( 4, 5, 'Best sushi in town',      '2026-09-18 22:00'),
    ( 6, 3, 'Wrap was cold',           '2026-09-22 13:30'),
    ( 7, 4, NULL,                      '2026-09-25 21:30'),
    ( 8, 2, 'Wrong dessert delivered', '2026-09-28 20:00'),
    ( 9, 5, 'Tavce like at home',      '2026-10-01 15:30'),
    (13, 4, NULL,                      '2026-10-05 21:00'),
    (14, 5, 'Fast!',                   '2026-10-06 14:10'),
    (19, 3, 'Rice was dry',            '2026-10-04 21:30');

INSERT INTO wallet (customer_id, balance) VALUES
    (1, 500), (2, 1200), (3, 300), (4, 0), (5, 750), (6, 150);

-- Continue the identity sequences after the explicit ids.
SELECT setval(pg_get_serial_sequence('customer', 'id'),       (SELECT max(id) FROM customer));
SELECT setval(pg_get_serial_sequence('address', 'id'),        (SELECT max(id) FROM address));
SELECT setval(pg_get_serial_sequence('restaurant', 'id'),     (SELECT max(id) FROM restaurant));
SELECT setval(pg_get_serial_sequence('menu_item', 'id'),      (SELECT max(id) FROM menu_item));
SELECT setval(pg_get_serial_sequence('courier', 'id'),        (SELECT max(id) FROM courier));
SELECT setval(pg_get_serial_sequence('customer_order', 'id'), (SELECT max(id) FROM customer_order));
SELECT setval(pg_get_serial_sequence('payment', 'id'),        (SELECT max(id) FROM payment));

COMMIT;

ANALYZE;

```

