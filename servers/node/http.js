import http from 'node:http';
import { port, items, dbItem, cacheItem, validOrder, orderResult } from './common.js';

const send = (res, status, body) => {
  res.writeHead(status, { 'content-type': 'application/json', 'content-length': Buffer.byteLength(body) });
  res.end(body);
};
const readBody = (req) => new Promise((resolve, reject) => {
  const chunks = [];
  req.on('data', (c) => chunks.push(c)).on('end', () => resolve(Buffer.concat(chunks).toString())).on('error', reject);
});

http.createServer(async (req, res) => {
  try {
    const url = req.url;
    if (req.method === 'POST' && url === '/orders') {
      let o;
      try { o = JSON.parse(await readBody(req)); } catch { return send(res, 422, '{"error":"invalid"}'); }
      if (!validOrder(o)) return send(res, 422, '{"error":"invalid"}');
      return send(res, 201, JSON.stringify(orderResult(o)));
    }
    if (url === '/json') return send(res, 200, JSON.stringify({ message: 'Hello, World!' }));
    if (url === '/items') return send(res, 200, JSON.stringify(items));
    if (url.startsWith('/db/')) {
      const row = await dbItem(Number(url.slice(4)));
      return row ? send(res, 200, JSON.stringify(row)) : send(res, 404, '{"error":"not found"}');
    }
    if (url.startsWith('/cache/')) {
      const v = await cacheItem(url.slice(7));
      return v ? send(res, 200, v) : send(res, 404, '{"error":"not found"}');
    }
    send(res, 404, '{"error":"not found"}');
  } catch (e) { console.error(e); send(res, 500, '{"error":"internal"}'); }
}).listen(port, '127.0.0.1', 1024);
