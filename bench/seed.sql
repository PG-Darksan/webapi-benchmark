DROP TABLE IF EXISTS items;
CREATE TABLE items (id integer PRIMARY KEY, name text NOT NULL, price integer NOT NULL, stock integer NOT NULL, description text NOT NULL);
INSERT INTO items
SELECT i, 'Item ' || lpad(i::text, 5, '0'), (i * 37) % 9900 + 100, (i * 13) % 500,
       'Benchmark item number ' || i || ' with a short description.'
FROM generate_series(1, 10000) AS i;
VACUUM ANALYZE items;
