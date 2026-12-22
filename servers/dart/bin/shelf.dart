import 'dart:typed_data';

import 'package:bench/common.dart';
import 'package:shelf/shelf.dart';
import 'package:shelf/shelf_io.dart' as io;
import 'package:shelf_router/shelf_router.dart';

const _headers = {'content-type': 'application/json'};

Response send(int status, Object body) =>
    Response(status, body: jsonUtf8.encode(body), headers: _headers);

Response notFound() => send(404, {'error': 'not found'});

Future<void> main() async {
  final store = await Store.open();
  final app = Router(notFoundHandler: (_) => notFound())
    ..get('/json', (Request _) => send(200, {'message': 'Hello, World!'}))
    ..get('/items', (Request _) => send(200, store.items))
    ..post('/orders', (Request req) async {
      final body = BytesBuilder(copy: false);
      await req.read().forEach(body.add);
      final result = processOrder(body.takeBytes());
      return result == null
          ? send(422, {'error': 'invalid'})
          : send(201, result);
    })
    ..get('/db/<id|[0-9]+>', (Request _, String id) async {
      final item = await store.dbItem(int.parse(id));
      return item == null ? notFound() : send(200, item);
    })
    ..get('/cache/<id>', (Request _, String id) async {
      final v = await store.cacheItem(id);
      return v == null
          ? notFound()
          : Response.ok(utf8Bytes(v), headers: _headers);
    });
  await io.serve(app.call, '127.0.0.1', port, backlog: 1024);
}
