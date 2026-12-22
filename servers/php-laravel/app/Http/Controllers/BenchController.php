<?php

namespace App\Http\Controllers;

use App\Models\Item;
use Illuminate\Http\JsonResponse;
use Illuminate\Http\Request;
use Illuminate\Http\Response;
use Illuminate\Support\Facades\Redis;

class BenchController
{
    public function hello(): JsonResponse
    {
        return response()->json(['message' => 'Hello, World!']);
    }

    public function items(): JsonResponse
    {
        // OPcache の共有メモリに載る定数配列
        return response()->json(require base_path('../shared/items.php'));
    }

    public function orders(Request $request): JsonResponse
    {
        $o = $request->validate([
            'customer' => 'required|string|max:100',
            'email' => ['required', 'string', 'regex:/^[^@\s]+@[^@\s]+$/'],
            'items' => 'required|array|list|min:1|max:100',
            'items.*.sku' => 'required|string',
            'items.*.qty' => 'required|integer:strict|min:1|max:1000',
            'items.*.price' => 'required|integer:strict|min:0|max:10000000',
        ]);
        $total = array_sum(array_map(fn ($i) => $i['qty'] * $i['price'], $o['items']));

        return response()->json(['customer' => $o['customer'], 'count' => count($o['items']), 'total' => $total], 201);
    }

    public function db(int $id): JsonResponse
    {
        $item = Item::find($id);

        return $item ? response()->json($item) : response()->json(['error' => 'not found'], 404);
    }

    public function cached(string $id): Response|JsonResponse
    {
        $v = Redis::get("item:$id");

        return $v ? response($v, 200, ['Content-Type' => 'application/json']) : response()->json(['error' => 'not found'], 404);
    }
}
