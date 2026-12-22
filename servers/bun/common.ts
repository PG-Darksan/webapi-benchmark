import { SQL, RedisClient } from 'bun';

export const port = Number(process.env.PORT ?? 8080);
export const items = await Bun.file(new URL('../shared/items.json', import.meta.url)).json();
const sql = new SQL(process.env.DATABASE_URL!, { max: 16 });
const redis = new RedisClient(process.env.REDIS_URL!);
await redis.connect();

export async function dbItem(id: number) {
  const rows = await sql`SELECT id, name, price, stock, description FROM items WHERE id = ${id}`;
  return rows[0];
}
export const cacheItem = (id: string) => redis.get(`item:${id}`);

const EMAIL = /^[^@\s]+@[^@\s]+$/;
const isInt = (v: any, min: number, max: number) => Number.isInteger(v) && v >= min && v <= max;
export function validOrder(o: any) {
  return o !== null && typeof o === 'object'
    && typeof o.customer === 'string' && o.customer.length >= 1 && o.customer.length <= 100
    && typeof o.email === 'string' && EMAIL.test(o.email)
    && Array.isArray(o.items) && o.items.length >= 1 && o.items.length <= 100
    && o.items.every((i: any) => i !== null && typeof i === 'object'
      && typeof i.sku === 'string' && i.sku.length >= 1
      && isInt(i.qty, 1, 1000) && isInt(i.price, 0, 10_000_000));
}
export function orderResult(o: any) {
  let total = 0;
  for (const i of o.items) total += i.qty * i.price;
  return { customer: o.customer, count: o.items.length, total };
}
