# frozen_string_literal: true
require "json"
require "pg"
require "redis"
require "connection_pool"

ITEMS = JSON.parse(File.read(File.join(ENV.fetch("SHARED_DIR"), "items.json")))
SQL = "SELECT id, name, price, stock, description FROM items WHERE id = $1"
DB = ConnectionPool.new(size: 5) do
  c = PG.connect(ENV.fetch("DATABASE_URL"))
  c.type_map_for_results = PG::BasicTypeMapForResults.new(c)
  c.prepare("item", SQL)
  c
end
CACHE = ConnectionPool.new(size: 5) { Redis.new(url: ENV.fetch("REDIS_URL")) }
EMAIL = /\A[^@\s]+@[^@\s]+\z/

class App
  def raw(status, body) = [status, { "content-type" => "application/json", "content-length" => body.bytesize.to_s }, [body]]
  def send_json(status, value) = raw(status, JSON.generate(value))
  def int?(v, min, max) = v.is_a?(Integer) && v >= min && v <= max

  def valid?(o)
    o.is_a?(Hash) &&
      o["customer"].is_a?(String) && o["customer"].length.between?(1, 100) &&
      o["email"].is_a?(String) && EMAIL.match?(o["email"]) &&
      o["items"].is_a?(Array) && o["items"].length.between?(1, 100) &&
      o["items"].all? do |i|
        i.is_a?(Hash) && i["sku"].is_a?(String) && !i["sku"].empty? && int?(i["qty"], 1, 1000) && int?(i["price"], 0, 10_000_000)
      end
  end

  def call(env)
    path = env["PATH_INFO"]
    if path == "/json" then send_json(200, { message: "Hello, World!" })
    elsif path == "/items" then send_json(200, ITEMS)
    elsif path == "/orders" && env["REQUEST_METHOD"] == "POST"
      o = begin
        JSON.parse(env["rack.input"].read)
      rescue JSON::ParserError
        nil
      end
      return send_json(422, { error: "invalid" }) unless valid?(o)
      send_json(201, { customer: o["customer"], count: o["items"].length, total: o["items"].sum { |i| i["qty"] * i["price"] } })
    elsif path.start_with?("/db/")
      row = DB.with { |c| c.exec_prepared("item", [path[4..].to_i]).first }
      row ? send_json(200, row) : send_json(404, { error: "not found" })
    elsif path.start_with?("/cache/")
      v = CACHE.with { |r| r.get("item:#{path[7..]}") }
      v ? raw(200, v) : send_json(404, { error: "not found" })
    else send_json(404, { error: "not found" })
    end
  end
end

DB.with { |c| c }
run App.new
