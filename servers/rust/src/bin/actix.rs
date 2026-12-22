use actix_web::{get, post, web, App, HttpResponse, HttpServer, Responder};
use bench::*;

fn not_found() -> HttpResponse { HttpResponse::NotFound().json(Error { error: "not found" }) }
fn internal() -> HttpResponse { HttpResponse::InternalServerError().json(Error { error: "internal" }) }

#[get("/json")]
async fn hello() -> impl Responder { HttpResponse::Ok().json(Message { message: "Hello, World!" }) }
#[get("/items")]
async fn items(s: web::Data<Store>) -> impl Responder { HttpResponse::Ok().json(&*s.items) }
#[post("/orders")]
async fn orders(body: web::Bytes) -> impl Responder {
    match serde_json::from_slice::<Order>(&body) {
        Ok(o) if o.valid() => HttpResponse::Created().json(o.result()),
        _ => HttpResponse::UnprocessableEntity().json(Error { error: "invalid" }),
    }
}
#[get("/db/{id}")]
async fn db(s: web::Data<Store>, id: web::Path<i32>) -> impl Responder {
    match s.db_item(*id).await { Ok(Some(i)) => HttpResponse::Ok().json(i), Ok(None) => not_found(), Err(_) => internal() }
}
#[get("/cache/{id}")]
async fn cache(s: web::Data<Store>, id: web::Path<String>) -> impl Responder {
    match s.cache_item(&id).await {
        Ok(Some(v)) => HttpResponse::Ok().content_type("application/json").body(v),
        Ok(None) => not_found(), Err(_) => internal(),
    }
}

#[actix_web::main]
async fn main() -> std::io::Result<()> {
    let store = web::Data::new(Store::open().await.unwrap());
    HttpServer::new(move || App::new().app_data(store.clone()).service(hello).service(items).service(orders).service(db).service(cache))
        .bind(("127.0.0.1", port()))?.run().await
}
