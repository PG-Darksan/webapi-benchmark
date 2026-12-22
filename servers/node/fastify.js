import Fastify from 'fastify';
import { port, items, dbItem, cacheItem, orderResult } from './common.js';

const app = Fastify({ logger: false });
const itemSchema = {
  type: 'object',
  properties: { id: { type: 'integer' }, name: { type: 'string' }, price: { type: 'integer' }, stock: { type: 'integer' }, description: { type: 'string' } },
};
const orderSchema = {
  type: 'object', required: ['customer', 'email', 'items'],
  properties: {
    customer: { type: 'string', minLength: 1, maxLength: 100 },
    email: { type: 'string', pattern: '^[^@\\s]+@[^@\\s]+$' },
    items: {
      type: 'array', minItems: 1, maxItems: 100,
      items: {
        type: 'object', required: ['sku', 'qty', 'price'],
        properties: { sku: { type: 'string', minLength: 1 }, qty: { type: 'integer', minimum: 1, maximum: 1000 }, price: { type: 'integer', minimum: 0, maximum: 10000000 } },
      },
    },
  },
};
app.setErrorHandler((err, req, reply) => reply.code(err.statusCode === 400 ? 422 : 500).send({ error: 'invalid' }));
app.get('/json', { schema: { response: { 200: { type: 'object', properties: { message: { type: 'string' } } } } } }, async () => ({ message: 'Hello, World!' }));
app.get('/items', { schema: { response: { 200: { type: 'array', items: itemSchema } } } }, async () => items);
app.post('/orders', { schema: { body: orderSchema } }, async (req, reply) => { reply.code(201); return orderResult(req.body); });
app.get('/db/:id', { schema: { response: { 200: itemSchema } } }, async (req, reply) => {
  const row = await dbItem(Number(req.params.id));
  if (!row) { reply.code(404); return { error: 'not found' }; }
  return row;
});
app.get('/cache/:id', async (req, reply) => {
  const v = await cacheItem(req.params.id);
  if (!v) { reply.code(404); return { error: 'not found' }; }
  return reply.type('application/json').send(v);
});
await app.listen({ port, host: '127.0.0.1', backlog: 1024 });
