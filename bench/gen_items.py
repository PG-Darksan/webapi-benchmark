#!/usr/bin/env python3
"""全実装が共有するデータを作る: servers/shared/items.json と items.php、DB投入用 seed.sql"""
import json, pathlib
root = pathlib.Path(__file__).resolve().parent.parent
shared = root / "servers" / "shared"
shared.mkdir(exist_ok=True)

def item(i):
    return {"id": i, "name": f"Item {i:05d}", "price": (i * 37) % 9900 + 100,
            "stock": (i * 13) % 500, "description": f"Benchmark item number {i} with a short description."}

items = [item(i) for i in range(1, 1001)]
(shared / "items.json").write_text(json.dumps(items, separators=(",", ":")))
rows = ",\n".join("['id'=>%d,'name'=>'%s','price'=>%d,'stock'=>%d,'description'=>'%s']" % tuple(x.values()) for x in items)
(shared / "items.php").write_text("<?php\nreturn [\n" + rows + "\n];\n")

with open(root / "bench" / "seed.sql", "w") as f:
    f.write("""DROP TABLE IF EXISTS items;
CREATE TABLE items (id integer PRIMARY KEY, name text NOT NULL, price integer NOT NULL, stock integer NOT NULL, description text NOT NULL);
INSERT INTO items
SELECT i, 'Item ' || lpad(i::text, 5, '0'), (i * 37) % 9900 + 100, (i * 13) % 500,
       'Benchmark item number ' || i || ' with a short description.'
FROM generate_series(1, 10000) AS i;
VACUUM ANALYZE items;
""")
