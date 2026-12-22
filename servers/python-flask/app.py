import json, os, pathlib, re

import redis
from flask import Flask, Response, jsonify, request
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

app = Flask(__name__)
ITEMS = json.loads((pathlib.Path(__file__).parent.parent / "shared/items.json").read_text())
pool = ConnectionPool(os.environ["DATABASE_URL"], min_size=1, max_size=4, open=True,
                      kwargs={"row_factory": dict_row, "autocommit": True})
cache = redis.Redis.from_url(os.environ["REDIS_URL"])
EMAIL = re.compile(r"^[^@\s]+@[^@\s]+$")


def is_int(v, lo, hi):
    return type(v) is int and lo <= v <= hi


def valid(o):
    return (isinstance(o, dict)
            and isinstance(o.get("customer"), str) and 1 <= len(o["customer"]) <= 100
            and isinstance(o.get("email"), str) and EMAIL.match(o["email"]) is not None
            and isinstance(o.get("items"), list) and 1 <= len(o["items"]) <= 100
            and all(isinstance(i, dict) and isinstance(i.get("sku"), str) and i["sku"]
                    and is_int(i.get("qty"), 1, 1000) and is_int(i.get("price"), 0, 10_000_000) for i in o["items"]))


@app.get("/json")
def hello():
    return jsonify(message="Hello, World!")


@app.get("/items")
def items():
    return jsonify(ITEMS)


@app.post("/orders")
def orders():
    o = request.get_json(silent=True)
    if not valid(o):
        return jsonify(error="invalid"), 422
    return jsonify(customer=o["customer"], count=len(o["items"]), total=sum(i["qty"] * i["price"] for i in o["items"])), 201


@app.get("/db/<int:id>")
def db(id):
    with pool.connection() as c:
        row = c.execute("SELECT id, name, price, stock, description FROM items WHERE id = %s", (id,)).fetchone()
    return jsonify(row) if row else (jsonify(error="not found"), 404)


@app.get("/cache/<id>")
def cached(id):
    v = cache.get(f"item:{id}")
    return Response(v, mimetype="application/json") if v else (jsonify(error="not found"), 404)
