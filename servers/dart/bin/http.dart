import 'dart:io';
import 'dart:typed_data';

import 'package:bench/common.dart';

void raw(HttpResponse res, int status, List<int> body) {
  res
    ..statusCode = status
    ..headers.contentType = ContentType.json
    ..contentLength = body.length
    ..add(body)
    ..close();
}

void send(HttpResponse res, int status, Object body) =>
    raw(res, status, jsonUtf8.encode(body));

void notFound(HttpResponse res) => send(res, 404, {'error': 'not found'});

Future<void> main() async {
  final store = await Store.open();
  final server = await HttpServer.bind('127.0.0.1', port, backlog: 1024);

  Future<void> handle(HttpRequest req) async {
    final res = req.response;
    final path = req.uri.path;
    if (path == '/json') {
      send(res, 200, {'message': 'Hello, World!'});
    } else if (path == '/items') {
      send(res, 200, store.items);
    } else if (path == '/orders' && req.method == 'POST') {
      final body = BytesBuilder(copy: false);
      await req.forEach(body.add);
      final result = processOrder(body.takeBytes());
      result == null
          ? send(res, 422, {'error': 'invalid'})
          : send(res, 201, result);
    } else if (path.startsWith('/db/')) {
      final item = await store.dbItem(int.parse(path.substring(4)));
      item == null ? notFound(res) : send(res, 200, item);
    } else if (path.startsWith('/cache/')) {
      final v = await store.cacheItem(path.substring(7));
      v == null ? notFound(res) : raw(res, 200, utf8Bytes(v));
    } else {
      notFound(res);
    }
  }

  server.listen((req) async {
    try {
      await handle(req);
    } catch (e, st) {
      stderr.writeln('$e\n$st');
      try {
        send(req.response, 500, {'error': 'internal'});
      } catch (_) {} // すでに応答を始めていた場合
    }
  });
}
