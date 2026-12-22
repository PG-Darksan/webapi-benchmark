import { Hono } from 'hono';
import { port, items, dbItem, cacheItem, validOrder, orderResult } from './common';

const app = new Hono();
app.get('/json', (c) => c.json({ message: 'Hello, World!' }));
app.get('/items', (c) => c.json(items));
app.post('/orders', async (c) => {
  let o: any;
  try { o = await c.req.json(); } catch { return c.json({ error: 'invalid' }, 422); }
  if (!validOrder(o)) return c.json({ error: 'invalid' }, 422);
  return c.json(orderResult(o), 201);
});
app.get('/db/:id', async (c) => {
  const row = await dbItem(Number(c.req.param('id')));
  return row ? c.json(row) : c.json({ error: 'not found' }, 404);
});
app.get('/cache/:id', async (c) => {
  const v = await cacheItem(c.req.param('id'));
  return v ? c.body(v, 200, { 'content-type': 'application/json' }) : c.json({ error: 'not found' }, 404);
});
Bun.serve({ port, hostname: '127.0.0.1', fetch: app.fetch });
