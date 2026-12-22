import { port, items, dbItem, cacheItem, validOrder, orderResult } from './common';

const notFound = () => Response.json({ error: 'not found' }, { status: 404 });
Bun.serve({
  port, hostname: '127.0.0.1',
  routes: {
    '/json': () => Response.json({ message: 'Hello, World!' }),
    '/items': () => Response.json(items),
    '/orders': {
      POST: async (req) => {
        let o: any;
        try { o = await req.json(); } catch { return Response.json({ error: 'invalid' }, { status: 422 }); }
        if (!validOrder(o)) return Response.json({ error: 'invalid' }, { status: 422 });
        return Response.json(orderResult(o), { status: 201 });
      },
    },
    '/db/:id': async (req) => {
      const row = await dbItem(Number(req.params.id));
      return row ? Response.json(row) : notFound();
    },
    '/cache/:id': async (req) => {
      const v = await cacheItem(req.params.id);
      return v ? new Response(v, { headers: { 'content-type': 'application/json' } }) : notFound();
    },
  },
  fetch: notFound,
});
