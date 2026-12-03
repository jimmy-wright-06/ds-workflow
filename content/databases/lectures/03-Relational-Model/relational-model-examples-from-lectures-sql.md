# Relational Model - SQL Examples
```sql
-- =============================================================================
-- Lecture 3 · The relational model and ER-to-relational mapping
-- File:   03-relational-model-slides-zdravevski-examples.sql
-- Slides: 03-relational-model-slides-zdravevski-en.pdf (English) and 03-relational-model-slides-zdravevski-mk.pdf (Macedonian);
--         both have the same slide numbers. "(slide N)" and "-- slide N" below point to them.
--
-- Run first, once (the script comes with Lecture 1):
--   createdb finkieats
--   psql -d finkieats -f 01-er-model-slides-zdravevski-finkieats.sql
-- Then:
--   psql -d finkieats -f 03-relational-model-slides-zdravevski-examples.sql
--
-- Errors are intentional: they show the DBMS rejecting invalid data.
-- Everything is rolled back at the end.
-- =============================================================================
SET timezone = 'Europe/Skopje';
BEGIN;

-- ------------------------------------------------------------- 1. domain constraints   (slide 13)
SAVEPOINT s;
INSERT INTO menu_item (restaurant_id, name, price) VALUES (1, 'Free burek', -5);
ROLLBACK TO s;
INSERT INTO menu_item (restaurant_id, name, price) VALUES (1, 'Burek', 'cheap');
ROLLBACK TO s;

-- ------------------------------------------------------------- 2. key constraints   (slides 14-15)
INSERT INTO customer (email, full_name) VALUES ('ana@finki.example', 'Another Ana');
ROLLBACK TO s;

-- ------------------------------------------------------------- 3. entity integrity   (slide 15)
INSERT INTO review (customer_order_id, rating) VALUES (NULL, 5);
ROLLBACK TO s;

-- ------------------------------------------------------------- 4. referential integrity   (slides 16-18)
INSERT INTO customer_order (customer_id, restaurant_id, address_id) VALUES (99, 1, 1);
ROLLBACK TO s;
DELETE FROM restaurant WHERE id = 3;                 -- Pizza Vardar has orders: NO ACTION
ROLLBACK TO s;

-- ON DELETE CASCADE: deleting an order removes its lines, payment and review
SELECT count(*) AS lines_before FROM order_item WHERE customer_order_id = 2;
DELETE FROM customer_order WHERE id = 2;
SELECT count(*) AS lines_after FROM order_item WHERE customer_order_id = 2;
ROLLBACK TO s;

-- ON DELETE SET NULL (referral) and CASCADE (addresses)
INSERT INTO customer (email, full_name, referred_by_id) VALUES ('goran@finki.example', 'Goran Lazarov', 8);
DELETE FROM customer WHERE id = 8;                   -- Filip: no orders
SELECT full_name, referred_by_id FROM customer WHERE email = 'goran@finki.example';
SELECT count(*) AS filips_addresses FROM address WHERE customer_id = 8;
ROLLBACK TO s;

-- ------------------------------------------------------------- 4b. updates and the constraints they can break   (slides 19-21)
UPDATE menu_item SET price = -10 WHERE id = 5;                         -- a plain attribute: only its CHECK
ROLLBACK TO s;
UPDATE menu_item SET price = 300 WHERE id = 5;                         -- accepted
UPDATE customer_order SET courier_id = 99 WHERE id = 15;               -- a foreign key: courier 99 does not exist
ROLLBACK TO s;
UPDATE customer_order SET courier_id = 2 WHERE id = 15;                -- accepted
UPDATE restaurant SET id = 99 WHERE id = 3;                            -- a surrogate key: GENERATED ALWAYS cannot change
ROLLBACK TO s;
UPDATE order_item SET menu_item_id = 6
WHERE customer_order_id = 7 AND menu_item_id = 5;                      -- a composite key: (7, 6) exists already
ROLLBACK TO s;

-- ON UPDATE: a lookup table with a natural key
CREATE TABLE cuisine (
    code  text PRIMARY KEY,
    label text NOT NULL
);
INSERT INTO cuisine SELECT DISTINCT cuisine, initcap(cuisine) FROM restaurant;
ALTER TABLE restaurant ADD CONSTRAINT restaurant_cuisine_fk FOREIGN KEY (cuisine) REFERENCES cuisine (code);
SAVEPOINT s;
UPDATE cuisine SET code = 'seafood' WHERE code = 'fish';               -- NO ACTION (the default): rejected
ROLLBACK TO s;
ALTER TABLE restaurant DROP CONSTRAINT restaurant_cuisine_fk,
    ADD CONSTRAINT restaurant_cuisine_fk FOREIGN KEY (cuisine) REFERENCES cuisine (code) ON UPDATE CASCADE;
UPDATE cuisine SET code = 'seafood' WHERE code = 'fish';               -- CASCADE: the restaurants follow
SELECT name, cuisine FROM restaurant WHERE cuisine = 'seafood';
SAVEPOINT s;

-- ------------------------------------------------------------- 5. mapping a specialization   (slides 34-35)
-- Each option lives in its own schema, so the tables can have the names used on the slides.
-- (A) one table per class, joined by a shared primary key
CREATE SCHEMA option_a;
SET search_path = option_a, public;
CREATE TABLE payment (
    id      bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    amount  numeric(9,2) NOT NULL,
    paid_at timestamptz
);
CREATE TABLE card_payment (
    payment_id bigint PRIMARY KEY CONSTRAINT card_payment_payment_id_fk REFERENCES payment (id) ON DELETE CASCADE,
    card_last4 char(4) NOT NULL,
    auth_code  text    NOT NULL
);
CREATE TABLE cash_payment (
    payment_id bigint PRIMARY KEY CONSTRAINT cash_payment_payment_id_fk REFERENCES payment (id) ON DELETE CASCADE,
    change_for numeric(9,2)
);

-- (C) a single table with a discriminator; CHECKs keep the subtype columns honest
CREATE SCHEMA option_c;
SET search_path = option_c, public;
CREATE TABLE payment (
    id         bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    method     text         NOT NULL CONSTRAINT payment_method_ck CHECK (method IN ('card', 'cash', 'wallet')),
    amount     numeric(9,2) NOT NULL,
    card_last4 char(4),
    auth_code  text,
    change_for numeric(9,2),
    wallet_id  bigint,
    CONSTRAINT payment_card_ck CHECK (
        (method =  'card' AND card_last4 IS NOT NULL AND auth_code IS NOT NULL) OR
        (method <> 'card' AND card_last4 IS NULL     AND auth_code IS NULL)),
    CONSTRAINT payment_wallet_ck CHECK ((method = 'wallet') = (wallet_id IS NOT NULL)),
    CONSTRAINT payment_cash_ck   CHECK (method = 'cash' OR change_for IS NULL)
);
INSERT INTO payment (method, amount, card_last4, auth_code) VALUES ('card', 300, '4242', 'A1B2');
SAVEPOINT s;
INSERT INTO payment (method, amount, card_last4) VALUES ('cash', 300, '4242');
ROLLBACK TO s;
RESET search_path;

-- ------------------------------------------------------------- 5b. multivalued attribute and n-ary relationship   (slide 31)
CREATE TABLE customer_phone (                      -- step 6: one row per value
    customer_id bigint NOT NULL REFERENCES customer (id) ON DELETE CASCADE,
    phone       text   NOT NULL,
    PRIMARY KEY (customer_id, phone)
);
ALTER TABLE menu_item ADD COLUMN tags text[] NOT NULL DEFAULT '{}';   -- PostgreSQL alternative: an array
UPDATE menu_item SET tags = '{spicy,popular}' WHERE id = 5;
SELECT name, tags FROM menu_item WHERE 'spicy' = ANY (tags);

CREATE TABLE professor (id bigint PRIMARY KEY, full_name text NOT NULL);
CREATE TABLE course    (id bigint PRIMARY KEY, title text NOT NULL);
CREATE TABLE semester  (id bigint PRIMARY KEY, label text NOT NULL);
CREATE TABLE teaching (                            -- step 7: one foreign key per participant
    professor_id bigint NOT NULL REFERENCES professor (id),
    course_id    bigint NOT NULL REFERENCES course (id),
    semester_id  bigint NOT NULL REFERENCES semester (id),
    room         text,
    PRIMARY KEY (professor_id, course_id, semester_id)
);

-- ------------------------------------------------------------- 5c. category (union type) with a surrogate key   (slide 37)
CREATE TABLE company (
    id         bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    vat_number text NOT NULL CONSTRAINT company_vat_number_uq UNIQUE,
    name       text NOT NULL
);
CREATE TABLE payer (
    id   bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    kind text NOT NULL CHECK (kind IN ('customer', 'company'))
);
ALTER TABLE customer ADD COLUMN payer_id bigint CONSTRAINT customer_payer_id_uq UNIQUE CONSTRAINT customer_payer_id_fk REFERENCES payer (id);
ALTER TABLE company  ADD COLUMN payer_id bigint CONSTRAINT company_payer_id_uq UNIQUE CONSTRAINT company_payer_id_fk REFERENCES payer (id);

-- ------------------------------------------------------------- 6. a cross-table rule with composite keys   (slide 38)
-- Rule: every line of an order must be a menu item of the order's restaurant.
ALTER TABLE menu_item      ADD CONSTRAINT menu_item_id_restaurant_id_uq      UNIQUE (id, restaurant_id);
ALTER TABLE customer_order ADD CONSTRAINT customer_order_id_restaurant_id_uq UNIQUE (id, restaurant_id);
ALTER TABLE order_item     ADD COLUMN restaurant_id bigint;
UPDATE order_item oi SET restaurant_id = o.restaurant_id
FROM customer_order o WHERE o.id = oi.customer_order_id;
ALTER TABLE order_item
    ALTER COLUMN restaurant_id SET NOT NULL,
    ADD CONSTRAINT order_item_customer_order_fk
        FOREIGN KEY (customer_order_id, restaurant_id) REFERENCES customer_order (id, restaurant_id) ON DELETE CASCADE,
    ADD CONSTRAINT order_item_menu_item_fk
        FOREIGN KEY (menu_item_id, restaurant_id) REFERENCES menu_item (id, restaurant_id);

SAVEPOINT s;
-- order 1 is at Burek Zora (restaurant 1); Margherita (item 10) belongs to Pizza Vardar (3)
INSERT INTO order_item (customer_order_id, menu_item_id, quantity, unit_price, restaurant_id) VALUES (1, 10, 1, 320, 1);
ROLLBACK TO s;

-- ------------------------------------------------------------- 7. COMPANY mapped the recommended way   (slides 41-51)
-- The textbook version (natural keys, Elmasri's names) is 01-er-model-slides-zdravevski-company.sql (Lecture 1).
-- Here: surrogate ids, descriptive names, ssn only UNIQUE, foreign keys named <table>_id or by their role.
CREATE SCHEMA company_recommended;
SET search_path = company_recommended, public;

-- step 1: regular entity types (slide 43); steps 3-4 add their foreign keys (slides 45-46)
CREATE TABLE employee (
    id             bigint        GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    ssn            char(9)       NOT NULL,
    first_name     text          NOT NULL,
    middle_initial char(1),
    last_name      text          NOT NULL,
    born_on        date,
    address        text,
    sex            char(1),
    salary         numeric(10,2),
    supervisor_id  bigint        CONSTRAINT employee_supervisor_id_fk REFERENCES employee (id),   -- step 4, recursive
    department_id  bigint        NOT NULL,                                                         -- step 4, FK below
    CONSTRAINT employee_ssn_uq UNIQUE (ssn),
    CONSTRAINT employee_sex_ck CHECK (sex IN ('M', 'F'))
);
CREATE TABLE department (
    id                 bigint  GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    number             integer NOT NULL,
    name               text    NOT NULL,
    manager_id         bigint  NOT NULL CONSTRAINT department_manager_id_fk REFERENCES employee (id),   -- step 3
    manager_started_on date,
    CONSTRAINT department_number_uq     UNIQUE (number),
    CONSTRAINT department_name_uq       UNIQUE (name),
    CONSTRAINT department_manager_id_uq UNIQUE (manager_id)
);
-- employee and department reference each other: the first foreign key is checked at COMMIT
ALTER TABLE employee ADD CONSTRAINT employee_department_id_fk
    FOREIGN KEY (department_id) REFERENCES department (id) DEFERRABLE INITIALLY DEFERRED;
CREATE TABLE project (
    id            bigint  GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    number        integer NOT NULL,
    name          text    NOT NULL,
    location      text,
    department_id bigint  NOT NULL CONSTRAINT project_department_id_fk REFERENCES department (id),   -- step 4
    CONSTRAINT project_number_uq UNIQUE (number),
    CONSTRAINT project_name_uq   UNIQUE (name)
);
-- step 2: the weak entity type (slide 44)
CREATE TABLE dependent (
    id           bigint  GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    employee_id  bigint  NOT NULL CONSTRAINT dependent_employee_id_fk REFERENCES employee (id) ON DELETE CASCADE,
    name         text    NOT NULL,
    sex          char(1),
    born_on      date,
    relationship text,
    CONSTRAINT dependent_employee_id_name_uq UNIQUE (employee_id, name)
);
-- step 5: the M:N relationship (slide 47)
CREATE TABLE works_on (
    employee_id bigint       NOT NULL CONSTRAINT works_on_employee_id_fk REFERENCES employee (id) ON DELETE CASCADE,
    project_id  bigint       NOT NULL CONSTRAINT works_on_project_id_fk  REFERENCES project (id),
    hours       numeric(3,1) CONSTRAINT works_on_hours_ck CHECK (hours >= 0),
    PRIMARY KEY (employee_id, project_id)
);
-- step 6: the multivalued attribute (slide 48)
CREATE TABLE department_location (
    department_id bigint NOT NULL CONSTRAINT department_location_department_id_fk REFERENCES department (id) ON DELETE CASCADE,
    location      text   NOT NULL,
    PRIMARY KEY (department_id, location)
);

-- a few textbook rows (Fig. 5.6), now with surrogate ids
INSERT INTO employee (id, ssn, first_name, middle_initial, last_name, born_on, sex, salary, supervisor_id, department_id)
OVERRIDING SYSTEM VALUE VALUES
    (1, '888665555', 'James',    'E', 'Borg',    '1937-11-10', 'M', 55000, NULL, 1),
    (2, '333445555', 'Franklin', 'T', 'Wong',    '1955-12-08', 'M', 40000, 1,    5),
    (3, '123456789', 'John',     'B', 'Smith',   '1965-01-09', 'M', 30000, 2,    5),
    (4, '987654321', 'Jennifer', 'S', 'Wallace', '1941-06-20', 'F', 43000, 1,    4);
INSERT INTO department (id, number, name, manager_id, manager_started_on) OVERRIDING SYSTEM VALUE VALUES
    (1, 1, 'Headquarters',   1, '1981-06-19'),
    (4, 4, 'Administration', 4, '1995-01-01'),
    (5, 5, 'Research',       2, '1988-05-22');
SET CONSTRAINTS employee_department_id_fk IMMEDIATE;      -- check the deferred foreign key now
INSERT INTO department_location (department_id, location) VALUES (1, 'Houston'), (5, 'Bellaire'), (5, 'Sugarland'), (5, 'Houston');
INSERT INTO project (id, number, name, location, department_id) OVERRIDING SYSTEM VALUE VALUES
    (1, 1, 'ProductX', 'Bellaire', 5), (2, 2, 'ProductY', 'Sugarland', 5), (3, 20, 'Reorganization', 'Houston', 1);
INSERT INTO works_on VALUES (3, 1, 32.5), (3, 2, 7.5), (2, 2, 10.0), (1, 3, NULL);
INSERT INTO dependent (employee_id, name, sex, born_on, relationship) VALUES
    (2, 'Alice', 'F', '1986-04-05', 'Daughter'), (3, 'Alice', 'F', '1988-12-30', 'Daughter');

-- who works on ProductY, in which department, under whom: every join is on an id
SELECT e.first_name || ' ' || e.last_name AS employee, d.name AS department,
       s.last_name AS supervisor, w.hours
FROM works_on w
JOIN project    p ON p.id = w.project_id
JOIN employee   e ON e.id = w.employee_id
JOIN department d ON d.id = e.department_id
LEFT JOIN employee s ON s.id = e.supervisor_id
WHERE p.name = 'ProductY'
ORDER BY employee;

-- a mistyped SSN is corrected in one row; nothing that refers to the employee changes
UPDATE employee SET ssn = '123456788' WHERE id = 3;
RESET search_path;

-- ------------------------------------------------------------- 8. EMPLOYEE and its three specializations   (slides 53-54)
CREATE SCHEMA employee_specialization;
SET search_path = employee_specialization, public;
CREATE TABLE trade_union (
    id   bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    name text NOT NULL CONSTRAINT trade_union_name_uq UNIQUE
);
CREATE TABLE employee (                                   -- {SECRETARY, TECHNICIAN, ENGINEER}: option C
    id               bigint  GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    ssn              char(9) NOT NULL CONSTRAINT employee_ssn_uq UNIQUE,
    first_name       text    NOT NULL,
    middle_initial   char(1),
    last_name        text    NOT NULL,
    born_on          date,
    address          text,
    job_type         text CONSTRAINT employee_job_type_ck CHECK (job_type IN ('secretary', 'technician', 'engineer')),
    typing_speed     integer,
    technician_grade text,
    engineering_type text,
    CONSTRAINT employee_job_columns_ck CHECK (
        (typing_speed IS NULL OR job_type = 'secretary')
        AND (technician_grade IS NULL OR job_type = 'technician')
        AND (engineering_type IS NULL OR job_type = 'engineer'))
);
CREATE TABLE manager (                                    -- {MANAGER}: option A
    employee_id bigint PRIMARY KEY CONSTRAINT manager_employee_id_fk REFERENCES employee (id) ON DELETE CASCADE
);
CREATE TABLE project (
    id         bigint  GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    number     integer NOT NULL CONSTRAINT project_number_uq UNIQUE,
    name       text    NOT NULL,
    manager_id bigint  CONSTRAINT project_manager_id_fk REFERENCES manager (employee_id)
);
CREATE TABLE salaried_employee (                          -- {SALARIED, HOURLY}: option A
    employee_id bigint PRIMARY KEY CONSTRAINT salaried_employee_employee_id_fk REFERENCES employee (id) ON DELETE CASCADE,
    salary      numeric(10,2) NOT NULL
);
CREATE TABLE hourly_employee (
    employee_id    bigint PRIMARY KEY CONSTRAINT hourly_employee_employee_id_fk REFERENCES employee (id) ON DELETE CASCADE,
    pay_scale      text   NOT NULL,
    trade_union_id bigint CONSTRAINT hourly_employee_trade_union_id_fk REFERENCES trade_union (id)
);
INSERT INTO employee (ssn, first_name, last_name, job_type, typing_speed) VALUES ('999887777', 'Alicia', 'Zelaya', 'secretary', 70);
SAVEPOINT s;
INSERT INTO employee (ssn, first_name, last_name, job_type, typing_speed) VALUES ('453453453', 'Joyce', 'English', 'engineer', 60);
ROLLBACK TO s;                                            -- an engineer with a typing speed: rejected by the CHECK
RESET search_path;

-- ------------------------------------------------------------- 9. UNIVERSITY: a lattice with a shared subclass   (slides 55-56)
CREATE SCHEMA university;
SET search_path = university, public;
CREATE TABLE person (
    id      bigint  GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    ssn     char(9) NOT NULL CONSTRAINT person_ssn_uq UNIQUE,
    name    text    NOT NULL,
    sex     char(1),
    address text,
    born_on date
);
CREATE TABLE employee  (person_id bigint PRIMARY KEY CONSTRAINT employee_person_id_fk  REFERENCES person (id) ON DELETE CASCADE, salary numeric(10,2));
CREATE TABLE alumnus   (person_id bigint PRIMARY KEY CONSTRAINT alumnus_person_id_fk   REFERENCES person (id) ON DELETE CASCADE);
CREATE TABLE alumnus_degree (                             -- the multivalued composite attribute Degrees
    person_id       bigint  NOT NULL CONSTRAINT alumnus_degree_person_id_fk REFERENCES alumnus (person_id) ON DELETE CASCADE,
    graduation_year integer NOT NULL,
    degree          text    NOT NULL,
    major           text,
    PRIMARY KEY (person_id, graduation_year, degree)
);
CREATE TABLE student   (person_id bigint PRIMARY KEY CONSTRAINT student_person_id_fk   REFERENCES person (id) ON DELETE CASCADE, major_department text);
CREATE TABLE staff     (person_id bigint PRIMARY KEY CONSTRAINT staff_person_id_fk     REFERENCES employee (person_id) ON DELETE CASCADE, position text);
CREATE TABLE faculty   (person_id bigint PRIMARY KEY CONSTRAINT faculty_person_id_fk   REFERENCES employee (person_id) ON DELETE CASCADE, rank text);
CREATE TABLE student_assistant (                          -- the shared subclass: one key, two foreign keys
    person_id    bigint PRIMARY KEY
        CONSTRAINT student_assistant_employee_fk REFERENCES employee (person_id) ON DELETE CASCADE
        CONSTRAINT student_assistant_student_fk  REFERENCES student (person_id)  ON DELETE CASCADE,
    percent_time numeric(4,1)
);
CREATE TABLE graduate_student      (person_id bigint PRIMARY KEY CONSTRAINT graduate_student_person_id_fk      REFERENCES student (person_id) ON DELETE CASCADE, degree_program text);
CREATE TABLE undergraduate_student (person_id bigint PRIMARY KEY CONSTRAINT undergraduate_student_person_id_fk REFERENCES student (person_id) ON DELETE CASCADE, class_year integer);
CREATE TABLE research_assistant    (person_id bigint PRIMARY KEY CONSTRAINT research_assistant_person_id_fk    REFERENCES student_assistant (person_id) ON DELETE CASCADE, project text);
CREATE TABLE teaching_assistant    (person_id bigint PRIMARY KEY CONSTRAINT teaching_assistant_person_id_fk    REFERENCES student_assistant (person_id) ON DELETE CASCADE, course text);

INSERT INTO person (id, ssn, name) OVERRIDING SYSTEM VALUE VALUES (1, '111111111', 'Marija'), (2, '222222222', 'Petar');
INSERT INTO employee VALUES (1, 900);  INSERT INTO student VALUES (1, 'Computer Science');
INSERT INTO student_assistant VALUES (1, 25);              -- Marija is both: allowed
INSERT INTO teaching_assistant VALUES (1, 'Databases');
SAVEPOINT s;
INSERT INTO student VALUES (2, 'Mathematics');
INSERT INTO student_assistant VALUES (2, 50);              -- Petar is not an employee: rejected
ROLLBACK TO s;
SELECT p.name, t.course FROM teaching_assistant t JOIN person p ON p.id = t.person_id;   -- skip three levels
RESET search_path;

ROLLBACK;

```