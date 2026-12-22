```sql
-- =============================================================================
-- Lecture 12 · Transactions (single-session part; the two-session demos are in 12-transactions-slides-zdravevski-concurrency-demo.py)
-- File:   12-transactions-slides-zdravevski-examples.sql
-- Slides: 12-transactions-slides-zdravevski-en.pdf (English) and 12-transactions-slides-zdravevski-mk.pdf (Macedonian);
--         both have the same slide numbers. "(slide N)" and "-- slide N" below point to them.
--
-- Run first, once (the script comes with Lecture 1):
--   createdb finkieats
--   psql -d finkieats -f 01-er-model-slides-zdravevski-finkieats.sql
-- Then:
--   psql -d finkieats -f 12-transactions-slides-zdravevski-examples.sql
--
-- Leaves the database unchanged. Errors are intentional.
-- =============================================================================
\pset footer off
SET timezone = 'Europe/Skopje';

-- slide 6
\echo '--- 1 atomicity: a transfer of 300 MKD from Elena (balance 300) to Marko, done right'
BEGIN;
UPDATE wallet SET balance = balance - 300 WHERE customer_id = 3;
UPDATE wallet SET balance = balance + 300 WHERE customer_id = 4;
SELECT customer_id, balance FROM wallet WHERE customer_id IN (3, 4) ORDER BY 1;
ROLLBACK;                                   -- change of mind: nothing happened
SELECT customer_id, balance FROM wallet WHERE customer_id IN (3, 4) ORDER BY 1;

-- slide 6
\echo '--- 2 an error aborts the whole transaction'
BEGIN;
UPDATE wallet SET balance = balance + 400 WHERE customer_id = 4;      -- Marko receives first ...
UPDATE wallet SET balance = balance - 400 WHERE customer_id = 3;      -- ... but Elena only has 300
SELECT balance FROM wallet WHERE customer_id = 4;                      -- refused: the transaction is aborted
COMMIT;                                                                -- reported as ROLLBACK
SELECT customer_id, balance FROM wallet WHERE customer_id IN (3, 4) ORDER BY 1;

-- slide 6
\echo '--- 3 savepoints: undo a part, keep the rest'
BEGIN;
INSERT INTO customer (email, full_name) VALUES ('goran@finki.example', 'Goran Lazarov');
SAVEPOINT before_wallet;
INSERT INTO wallet (customer_id, balance) VALUES (currval(pg_get_serial_sequence('customer', 'id')), -50);
ROLLBACK TO SAVEPOINT before_wallet;        -- only the failed step is undone
INSERT INTO wallet (customer_id, balance) VALUES (currval(pg_get_serial_sequence('customer', 'id')), 0);
SELECT c.full_name, w.balance FROM customer c JOIN wallet w ON w.customer_id = c.id WHERE c.email = 'goran@finki.example';
ROLLBACK;

-- slides 22-23
\echo '--- 4 isolation level and transaction ids'
SHOW default_transaction_isolation;
BEGIN ISOLATION LEVEL SERIALIZABLE;
SHOW transaction_isolation;
ROLLBACK;

-- slides 21-22
\echo '--- 5 MVCC: an UPDATE creates a new row version'
BEGIN;
SELECT ctid, xmin, xmax, balance FROM wallet WHERE customer_id = 1;
SELECT txid_current() AS my_transaction_id \gset
UPDATE wallet SET balance = balance - 100 WHERE customer_id = 1;
SELECT ctid, xmin, xmax, balance, xmin::text = :'my_transaction_id' AS created_by_me FROM wallet WHERE customer_id = 1;
ROLLBACK;
SELECT ctid, balance FROM wallet WHERE customer_id = 1;                -- the old version is visible again

-- slide 27
\echo '--- 6 the write-ahead log moves with every change'
SELECT pg_current_wal_insert_lsn() AS before \gset
BEGIN;
UPDATE wallet SET balance = balance + 1 WHERE customer_id = 1;
ROLLBACK;
SELECT pg_current_wal_insert_lsn() - :'before'::pg_lsn AS wal_bytes_written;
SHOW synchronous_commit;
SHOW wal_level;
```