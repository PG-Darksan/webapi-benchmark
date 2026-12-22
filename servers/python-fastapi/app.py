import json, os, pathlib
from contextlib import asynccontextmanager
from typing import Annotated

import asyncpg
import redis.asyncio as aioredis
from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field, StrictInt, StrictStr


class Item(BaseModel):
    id: int
    name: str
    price: int
    stock: int
    description: str


class OrderItem(BaseModel):
    sku: Annotated[StrictStr, Field(min_length=1)]
    qty: Annotated[StrictInt, Field(ge=1, le=1000)]
    price: Annotated[StrictInt, Field(ge=0, le=10_000_000)]


class Order(BaseModel):
    customer: Annotated[StrictStr, Field(min_length=1, max_length=100)]
    email: Annotated[StrictStr, Field(pattern=r"^[^@\s]+@[^@\s]+$")]
    items: Annotated[list[OrderItem], Field(min_length=1, max_length=100)]


class OrderResult(BaseModel):
    customer: str
    count: int
    total: int


class Message(BaseModel):
    message: str


ITEMS = [Item(**x) for x in json.loads((pathlib.Path(__file__).parent.parent / "shared/items.json").read_text())]
state = {}


@asynccontextmanager
async def lifespan(app):
    state["pg"] = await asyncpg.create_pool(os.environ["DATABASE_URL"], min_size=1, max_size=16)
    state["redis"] = aioredis.from_url(os.environ["REDIS_URL"], max_connections=64)
    yield


app = FastAPI(lifespan=lifespan)


@app.exception_handler(RequestValidationError)
async def invalid(request: Request, exc: RequestValidationError):
    return JSONResponse({"error": "invalid"}, status_code=422)


@app.get("/json")
async def hello() -> Message:
    return Message(message="Hello, World!")


@app.get("/items")
async def items() -> list[Item]:
    return ITEMS


@app.post("/orders", status_code=201)
async def orders(o: Order) -> OrderResult:
    return OrderResult(customer=o.customer, count=len(o.items), total=sum(i.qty * i.price for i in o.items))


@app.get("/db/{id}")
async def db(id: int) -> Item:
    row = await state["pg"].fetchrow("SELECT id, name, price, stock, description FROM items WHERE id = $1", id)
    if row is None:
        raise HTTPException(404)
    return Item(**row)


@app.get("/cache/{id}")
async def cache(id: str):
    v = await state["redis"].get(f"item:{id}")
    if v is None:
        raise HTTPException(404)
    return Response(v, media_type="application/json")
