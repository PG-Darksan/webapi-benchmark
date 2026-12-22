<?php

use App\Http\Controllers\BenchController;
use Illuminate\Support\Facades\Route;

Route::get('/json', [BenchController::class, 'hello']);
Route::get('/items', [BenchController::class, 'items']);
Route::post('/orders', [BenchController::class, 'orders']);
Route::get('/db/{id}', [BenchController::class, 'db'])->whereNumber('id');
Route::get('/cache/{id}', [BenchController::class, 'cached']);
