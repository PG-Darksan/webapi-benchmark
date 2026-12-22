import 'dart:convert';
import 'dart:io';

import 'package:postgres/postgres.dart';
import 'package:redis/redis.dart' show Command, RedisConnection;

final env = Platform.environment;
final port = int.parse(env['PORT'] ?? '8080');

/// 文字列を経由せずに UTF-8 のバイト列と相互変換する
final jsonUtf8 = json.fuse(utf8);
List<int> utf8Bytes(String s) => utf8.encode(s);

class Item {
  final int id, price, stock;
  final String name, description;
  const Item(this.id, this.name, this.price, this.stock, this.description);
  Item.fromJson(Map<String, dynamic> j)
    : this(j['id'], j['name'], j['price'], j['stock'], j['description']);
  Map<String, dynamic> toJson() => {
    'id': id,
    'name': name,
    'price': price,
    'stock': stock,
    'description': description,
  };
}

final _email = RegExp(r'^[^@\s]+@[^@\s]+$');
bool _isInt(Object? v, int min, int max) => v is int && v >= min && v <= max;

bool validOrder(Object? o) {
  if (o is! Map<String, dynamic>) return false;
  final customer = o['customer'], email = o['email'], items = o['items'];
  return customer is String &&
      customer.isNotEmpty &&
      customer.length <= 100 &&
      email is String &&
      _email.hasMatch(email) &&
      items is List &&
      items.isNotEmpty &&
      items.length <= 100 &&
      items.every((i) {
        if (i is! Map<String, dynamic>) return false;
        final sku = i['sku'];
        return sku is String &&
            sku.isNotEmpty &&
            _isInt(i['qty'], 1, 1000) &&
            _isInt(i['price'], 0, 10000000);
      });
}

/// 注文 JSON を読んで検証し、結果を返す。不正なら null
Map<String, dynamic>? processOrder(List<int> body) {
  Object? o;
  try {
    o = jsonUtf8.decode(body);
  } on FormatException {
    return null;
  }
  if (!validOrder(o)) return null;
  final order = o as Map<String, dynamic>;
  final items = order['items'] as List;
  var total = 0;
  for (final i in items) {
    total += (i['qty'] as int) * (i['price'] as int);
  }
  return {'customer': order['customer'], 'count': items.length, 'total': total};
}

class Store {
  final List<Item> items;
  final Pool _pg;
  final Command _redis;
  // 接続ごとに準備済みの文を使い回す (他の言語のドライバーと条件をそろえる)
  final _statements = Expando<Future<Statement>>();
  Store._(this.items, this._pg, this._redis);

  static Future<Store> open() async {
    final raw = await File('${env['SHARED_DIR']}/items.json').readAsBytes();
    final items = [
      for (final j in jsonUtf8.decode(raw) as List) Item.fromJson(j),
    ];
    final db = Uri.parse(env['DATABASE_URL']!);
    final user = db.userInfo.split(':');
    final pg = Pool.withEndpoints(
      [
        Endpoint(
          host: db.host,
          port: db.port,
          database: db.path.substring(1),
          username: user[0],
          password: user[1],
        ),
      ],
      settings: PoolSettings(maxConnectionCount: 16, sslMode: SslMode.disable),
    );
    final cache = Uri.parse(env['REDIS_URL']!);
    return Store._(
      items,
      pg,
      await RedisConnection().connect(cache.host, cache.port),
    );
  }

  Future<Item?> dbItem(int id) => _pg.withConnection((c) async {
    final st = await (_statements[c] ??= c.prepare(
      r'SELECT id, name, price, stock, description FROM items WHERE id = $1',
    ));
    final rows = await st.run([id]);
    if (rows.isEmpty) return null;
    final r = rows.first;
    return Item(
      r[0] as int,
      r[1] as String,
      r[2] as int,
      r[3] as int,
      r[4] as String,
    );
  });

  Future<String?> cacheItem(String id) async =>
      await _redis.get('item:$id') as String?;
}
