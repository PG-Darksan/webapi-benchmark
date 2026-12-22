use axum::{body::Bytes, extract::{Path, State}, http::{header, StatusCode}, response::{IntoResponse, Response}, routing::{get, post}, Json, Router};
use bench::*;

fn not_found() -> Response { (StatusCode::NOT_FOUND, Json(Error { error: "not found" })).into_response() }
fn internal() -> Response { (StatusCode::INTERNAL_SERVER_ERROR, Json(Error { error: "internal" })).into_response() }

async fn orders(body: Bytes) -> Response {
    match serde_json::from_slice::<Order>(&body) {
        Ok(o) if o.valid() => (StatusCode::CREATED, Json(o.result())).into_response(),
        _ => (StatusCode::UNPROCESSABLE_ENTITY, Json(Error { error: "invalid" })).into_response(),
    }
}
async fn db(State(s): State<Store>, Path(id): Path<i32>) -> Response {
    match s.db_item(id).await { Ok(Some(i)) => Json(i).into_response(), Ok(None) => not_found(), Err(_) => internal() }
}
async fn cache(State(s): State<Store>, Path(id): Path<String>) -> Response {
    match s.cache_item(&id).await {
        Ok(Some(v)) => ([(header::CONTENT_TYPE, "application/json")], v).into_response(),
        Ok(None) => not_found(), Err(_) => internal(),
    }
}

#[tokio::main]
async fn main() {
    let store = Store::open().await.unwrap();
    let app = Router::new()
        .route("/json", get(|| async { Json(Message { message: "Hello, World!" }) }))
        .route("/items", get(|State(s): State<Store>| async move { Json(&*s.items).into_response() }))
        .route("/orders", post(orders))
        .route("/db/{id}", get(db))
        .route("/cache/{id}", get(cache))
        .with_state(store);
    let l = tokio::net::TcpListener::bind(("127.0.0.1", port())).await.unwrap();
    axum::serve(l, app).await.unwrap();
}
