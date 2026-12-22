#!/usr/bin/env python3
"""全実装が同じ仕様どおりに応答するかを確認する。使い方: verify.py [実装キー ...]"""
import json, random, sys
from impls import IMPLS, ROOT
from lib import Server, request
from run import ENDPOINTS, wrk

ITEMS = json.loads((ROOT / "servers/shared/items.json").read_text())
ORDER = json.loads((ROOT / "bench/order.json").read_text())


def item(i):
    return {"id": i, "name": f"Item {i:05d}", "price": (i * 37) % 9900 + 100, "stock": (i * 13) % 500,
            "description": f"Benchmark item number {i} with a short description."}


def bad_orders():
    def mod(**kw):
        return json.dumps({**ORDER, **kw})
    first = ORDER["items"][0]
    yield "壊れたJSON", '{"customer":'
    yield "customer 空", mod(customer="")
    yield "customer 101文字", mod(customer="a" * 101)
    yield "email 不正", mod(email="taro.example.com")
    yield "items 空", mod(items=[])
    yield "items 欠落", json.dumps({k: v for k, v in ORDER.items() if k != "items"})
    yield "qty 0", mod(items=[{**first, "qty": 0}])
    yield "qty 1001", mod(items=[{**first, "qty": 1001}])
    yield "price 欠落", mod(items=[{"sku": "a", "qty": 1}])
    yield "price 負数", mod(items=[{**first, "price": -1}])
    yield "sku 空", mod(items=[{**first, "sku": ""}])


def check(key):
    errs = []

    def expect(name, got, status, body=None):
        st, ct, raw = got
        if st != status:
            errs.append(f"{name}: status {st} (期待 {status}) {raw[:120]!r}")
        elif body is not None:
            if not (ct or "").startswith("application/json"):
                errs.append(f"{name}: content-type {ct}")
            if json.loads(raw) != body:
                errs.append(f"{name}: 本文が違う {raw[:120]!r}")

    with Server(key) as s:
        expect("/json", request("GET", "/json"), 200, {"message": "Hello, World!"})
        expect("/items", request("GET", "/items"), 200, ITEMS)
        for i in [1, 10000, *random.sample(range(1, 10001), 5)]:
            expect(f"/db/{i}", request("GET", f"/db/{i}"), 200, item(i))
            expect(f"/cache/{i}", request("GET", f"/cache/{i}"), 200, item(i))
        expect("/db/999999", request("GET", "/db/999999"), 404)
        expect("/cache/999999", request("GET", "/cache/999999"), 404)
        total = sum(i["qty"] * i["price"] for i in ORDER["items"])
        expect("POST /orders", request("POST", "/orders", json.dumps(ORDER)), 201,
               {"customer": ORDER["customer"], "count": len(ORDER["items"]), "total": total})
        for name, body in bad_orders():
            expect(f"POST /orders ({name})", request("POST", "/orders", body), 422)
        for ep in ENDPOINTS:  # 1件ずつでは出ない停止やエラーを見つけるため、64接続でも確かめる
            try:
                wrk(ep, 1, 64)
            except RuntimeError as e:
                errs.append(f"並行アクセス {e}")
        size = len(request("GET", "/items")[2])
        print(f"{'NG' if errs else 'OK'}  {key:16s} 起動 {s.startup_s:6.3f}s  /items {size} bytes", *errs, sep="\n     " if errs else "", flush=True)
    return not errs


if __name__ == "__main__":
    ok = True
    for k in sys.argv[1:] or IMPLS:
        try:
            ok &= check(k)
        except Exception as e:
            ok = False
            print(f"NG  {k}: {e}", flush=True)
    sys.exit(0 if ok else 1)
