<?php
declare(strict_types=1);

function send(int $status, mixed $v): void { raw($status, json_encode($v, JSON_UNESCAPED_SLASHES | JSON_UNESCAPED_UNICODE)); }
function raw(int $status, string $body): void
{
    http_response_code($status);
    header('Content-Type: application/json');
    header('Content-Length: ' . strlen($body));
    echo $body;
}
function int_in(mixed $v, int $min, int $max): bool { return is_int($v) && $v >= $min && $v <= $max; }
function valid(mixed $o): bool
{
    if (!is_array($o)
        || !is_string($o['customer'] ?? null) || $o['customer'] === '' || mb_strlen($o['customer']) > 100
        || !is_string($o['email'] ?? null) || !preg_match('/^[^@\s]+@[^@\s]+$/', $o['email'])
        || !is_array($o['items'] ?? null) || !array_is_list($o['items']) || !$o['items'] || count($o['items']) > 100) return false;
    foreach ($o['items'] as $i) {
        if (!is_array($i) || !is_string($i['sku'] ?? null) || $i['sku'] === ''
            || !int_in($i['qty'] ?? null, 1, 1000) || !int_in($i['price'] ?? null, 0, 10_000_000)) return false;
    }
    return true;
}

$path = $_SERVER['REQUEST_URI'];
if ($path === '/json') {
    send(200, ['message' => 'Hello, World!']);
} elseif ($path === '/items') {
    // OPcache の共有メモリに載る定数配列なので、リクエストごとの再構築は発生しない
    send(200, require __DIR__ . '/../../shared/items.php');
} elseif ($path === '/orders' && $_SERVER['REQUEST_METHOD'] === 'POST') {
    $o = json_decode(file_get_contents('php://input'), true);
    if (!valid($o)) {
        send(422, ['error' => 'invalid']);
    } else {
        $total = 0;
        foreach ($o['items'] as $i) $total += $i['qty'] * $i['price'];
        send(201, ['customer' => $o['customer'], 'count' => count($o['items']), 'total' => $total]);
    }
} elseif (str_starts_with($path, '/db/')) {
    $db = new PDO(getenv('PDO_DSN'), getenv('PGUSER'), getenv('PGPASSWORD'), [
        PDO::ATTR_PERSISTENT => true, PDO::ATTR_ERRMODE => PDO::ERRMODE_EXCEPTION, PDO::PGSQL_ATTR_DISABLE_PREPARES => true,
    ]);
    $st = $db->prepare('SELECT id, name, price, stock, description FROM items WHERE id = ?');
    $st->execute([(int) substr($path, 4)]);
    $row = $st->fetch(PDO::FETCH_ASSOC);
    $row ? send(200, $row) : send(404, ['error' => 'not found']);
} elseif (str_starts_with($path, '/cache/')) {
    $r = new Redis();
    $r->pconnect('127.0.0.1', (int) getenv('REDIS_PORT'));
    $v = $r->get('item:' . substr($path, 7));
    $v !== false ? raw(200, $v) : send(404, ['error' => 'not found']);
} else {
    send(404, ['error' => 'not found']);
}
