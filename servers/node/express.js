import express from 'express';
import { port, items, dbItem, cacheItem, validOrder, orderResult } from './common.js';

const app = express();
app.use(express.json());
app.get('/json', (req, res) => res.json({ message: 'Hello, World!' }));
app.get('/items', (req, res) => res.json(items));
app.post('/orders', (req, res) => {
  if (!validOrder(req.body)) return res.status(422).json({ error: 'invalid' });
  res.status(201).json(orderResult(req.body));
});
app.get('/db/:id', async (req, res) => {
  const row = await dbItem(Number(req.params.id));
  row ? res.json(row) : res.status(404).json({ error: 'not found' });
});
app.get('/cache/:id', async (req, res) => {
  const v = await cacheItem(req.params.id);
  v ? res.type('json').send(v) : res.status(404).json({ error: 'not found' });
});
app.use((err, req, res, next) => res.status(err.type === 'entity.parse.failed' ? 422 : 500).json({ error: 'invalid' }));
app.listen(port, '127.0.0.1', 1024);
