# frozen_string_literal: true
# Rails (API モード) を1ファイルにまとめた構成。ミドルウェアは API モードの既定のまま。
ENV["RAILS_ENV"] ||= "production"
require "rails"
require "active_model/railtie"
require "active_record/railtie"
require "action_controller/railtie"
require "redis"
require "connection_pool"

class BenchApp < Rails::Application
  config.root = __dir__
  config.load_defaults 8.1
  config.api_only = true
  config.eager_load = true
  config.enable_reloading = false
  config.consider_all_requests_local = false
  config.secret_key_base = "benchmark-only"
  config.log_level = :warn
  config.logger = ActiveSupport::Logger.new($stderr)
  config.hosts.clear
  routes.append do
    get "/json", to: "bench#hello"
    get "/items", to: "bench#items"
    post "/orders", to: "bench#orders"
    get "/db/:id", to: "bench#db"
    get "/cache/:id", to: "bench#cached"
  end
end

ITEMS = JSON.parse(File.read(File.join(ENV.fetch("SHARED_DIR"), "items.json")))
CACHE = ConnectionPool.new(size: 5) { Redis.new(url: ENV.fetch("REDIS_URL")) }

ActiveSupport.on_load(:active_record) do
  class Item < ActiveRecord::Base
    self.table_name = "items"
  end
end

class OrderItem
  include ActiveModel::Model
  attr_accessor :sku, :qty, :price
  validates :sku, presence: true
  validates :qty, numericality: { only_integer: true, in: 1..1000 }
  validates :price, numericality: { only_integer: true, in: 0..10_000_000 }
end

class Order
  include ActiveModel::Model
  attr_accessor :customer, :email, :items
  validates :customer, presence: true, length: { maximum: 100 }
  validates :email, format: { with: /\A[^@\s]+@[^@\s]+\z/ }
  validates :items, length: { in: 1..100 }
  validate { errors.add(:items, :invalid) unless items.all?(&:valid?) }
end

class BenchController < ActionController::API
  wrap_parameters false
  rescue_from(ActiveRecord::RecordNotFound) { render json: { error: "not found" }, status: 404 }
  rescue_from(ActionDispatch::Http::Parameters::ParseError, ActionController::ParameterMissing) { render json: { error: "invalid" }, status: 422 }

  def hello = render(json: { message: "Hello, World!" })
  def items = render(json: ITEMS)

  def orders
    p = params.permit(:customer, :email, items: [:sku, :qty, :price])
    order = Order.new(customer: p[:customer], email: p[:email], items: (p[:items] || []).map { |i| OrderItem.new(i) })
    return render(json: { error: "invalid" }, status: 422) unless order.valid?
    render json: { customer: order.customer, count: order.items.length, total: order.items.sum { |i| i.qty * i.price } }, status: 201
  end

  def db = render(json: Item.find(params[:id]))

  def cached
    v = CACHE.with { |r| r.get("item:#{params[:id]}") }
    v ? render(json: v) : render(json: { error: "not found" }, status: 404)
  end
end

BenchApp.initialize!
run BenchApp
