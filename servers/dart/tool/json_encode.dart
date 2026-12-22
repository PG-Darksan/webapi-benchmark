// HTTP を通さず、1,000件の JSON 変換だけにかかる時間を測る。
// 使い方 (servers/dart で):
//   dart compile exe tool/json_encode.dart -o build/json_encode
//   SHARED_DIR=../shared taskset -c 0 build/json_encode
import 'dart:convert';
import 'dart:io';

import 'package:bench/common.dart';

void main() {
  final raw = File('${env['SHARED_DIR']}/items.json').readAsBytesSync();
  final items = [
    for (final j in jsonUtf8.decode(raw) as List) Item.fromJson(j),
  ];
  void run(String name, List<int> Function() encode) {
    for (var i = 0; i < 300; i++) {
      encode();
    }
    final times = [
      for (var i = 0; i < 1000; i++)
        (Stopwatch()
              ..start()
              ..run(encode))
            .elapsedMicroseconds,
    ]..sort();
    print('$name 中央値 ${times[500]} us');
  }

  for (var i = 0; i < 3; i++) {
    run('サーバーと同じ変換        ', () => jsonUtf8.encode(items));
    run('jsonEncode + utf8.encode', () => utf8.encode(jsonEncode(items)));
  }
}

extension on Stopwatch {
  void run(void Function() f) {
    f();
    stop();
  }
}
