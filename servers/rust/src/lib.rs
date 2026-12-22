use deadpool_postgres::{Manager, ManagerConfig, Pool, RecyclingMethod};
use redis::{aio::MultiplexedConnection, AsyncCommands};
use serde::{Deserialize, Serialize};
use tokio_postgres::NoTls;

#[derive(Serialize, Deserialize, Clone)]
pub struct Item { pub id: i32, pub name: String, pub price: i32, pub stock: i32, pub description: String }

#[derive(Deserialize)]
pub struct OrderItem { pub sku: String, pub qty: i64, pub price: i64 }

#[derive(Deserialize)]
pub struct Order { pub customer: String, pub email: String, pub items: Vec<OrderItem> }

#[derive(Serialize)]
pub struct OrderResult { pub customer: String, pub count: usize, pub total: i64 }

#[derive(Serialize)]
pub struct Message { pub message: &'static str }

#[derive(Serialize)]
pub struct Error { pub error: &'static str }

/// 正規表現 ^[^@\s]+@[^@\s]+$ と同じ判定
fn valid_email(s: &str) -> bool {
    match s.split_once('@') {
        Some((a, b)) => !a.is_empty() && !b.is_empty() && !b.contains('@') && !s.contains(char::is_whitespace),
        None => false,
    }
}

impl Order {
    pub fn valid(&self) -> bool {
        (1..=100).contains(&self.customer.chars().count())
            && valid_email(&self.email)
            && (1..=100).contains(&self.items.len())
            && self.items.iter().all(|i| !i.sku.is_empty() && (1..=1000).contains(&i.qty) && (0..=10_000_000).contains(&i.price))
    }
    pub fn result(self) -> OrderResult {
        let total = self.items.iter().map(|i| i.qty * i.price).sum();
        OrderResult { count: self.items.len(), total, customer: self.customer }
    }
}

#[derive(Clone)]
pub struct Store { pub items: std::sync::Arc<Vec<Item>>, pg: Pool, redis: MultiplexedConnection }

type Res<T> = Result<T, Box<dyn std::error::Error + Send + Sync>>;

impl Store {
    pub async fn open() -> Res<Self> {
        let raw = std::fs::read(format!("{}/items.json", std::env::var("SHARED_DIR")?))?;
        let mgr = Manager::from_config(std::env::var("DATABASE_URL")?.parse()?, NoTls,
            ManagerConfig { recycling_method: RecyclingMethod::Fast });
        Ok(Store {
            items: std::sync::Arc::new(serde_json::from_slice(&raw)?),
            pg: Pool::builder(mgr).max_size(16).build()?,
            redis: redis::Client::open(std::env::var("REDIS_URL")?)?.get_multiplexed_async_connection().await?,
        })
    }
    pub async fn db_item(&self, id: i32) -> Res<Option<Item>> {
        let c = self.pg.get().await?;
        let st = c.prepare_cached("SELECT id, name, price, stock, description FROM items WHERE id = $1").await?;
        Ok(c.query_opt(&st, &[&id]).await?.map(|r| Item {
            id: r.get(0), name: r.get(1), price: r.get(2), stock: r.get(3), description: r.get(4),
        }))
    }
    pub async fn cache_item(&self, id: &str) -> Res<Option<Vec<u8>>> {
        Ok(self.redis.clone().get(format!("item:{id}")).await?)
    }
}

pub fn port() -> u16 { std::env::var("PORT").ok().and_then(|p| p.parse().ok()).unwrap_or(8080) }
