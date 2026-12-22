package bench;

import com.fasterxml.jackson.core.type.TypeReference;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpServer;
import com.zaxxer.hikari.HikariConfig;
import com.zaxxer.hikari.HikariDataSource;
import java.io.File;
import java.io.IOException;
import java.net.InetSocketAddress;
import java.net.URI;
import java.nio.charset.StandardCharsets;
import java.util.List;
import java.util.concurrent.Executors;
import java.util.regex.Pattern;
import redis.clients.jedis.JedisPool;
import redis.clients.jedis.JedisPoolConfig;

public class Main {
    record Item(int id, String name, int price, int stock, String description) {}
    record OrderItem(String sku, Integer qty, Integer price) {}
    record Order(String customer, String email, List<OrderItem> items) {}
    record OrderResult(String customer, int count, long total) {}
    record Message(String message) {}
    record Err(String error) {}

    interface Handler { void handle(HttpExchange x) throws Exception; }

    static final ObjectMapper JSON = new ObjectMapper();
    static final Pattern EMAIL = Pattern.compile("^[^@\\s]+@[^@\\s]+$");

    static boolean valid(Order o) {
        if (o == null || o.customer == null || o.customer.isEmpty() || o.customer.length() > 100
                || o.email == null || !EMAIL.matcher(o.email).matches()
                || o.items == null || o.items.isEmpty() || o.items.size() > 100) return false;
        for (OrderItem i : o.items)
            if (i == null || i.sku == null || i.sku.isEmpty() || i.qty == null || i.qty < 1 || i.qty > 1000
                    || i.price == null || i.price < 0 || i.price > 10_000_000) return false;
        return true;
    }

    static void send(HttpExchange x, int status, byte[] body) throws IOException {
        x.getResponseHeaders().set("Content-Type", "application/json");
        x.sendResponseHeaders(status, body.length);
        x.getResponseBody().write(body);
    }
    static void send(HttpExchange x, int status, Object v) throws IOException { send(x, status, JSON.writeValueAsBytes(v)); }

    static void route(HttpServer s, String path, Handler h) {
        s.createContext(path, x -> {
            try (x) { h.handle(x); } catch (Exception e) { e.printStackTrace(); }
        });
    }

    public static void main(String[] args) throws Exception {
        List<Item> items = JSON.readValue(new File(System.getenv("SHARED_DIR"), "items.json"), new TypeReference<List<Item>>() {});
        URI pg = URI.create(System.getenv("DATABASE_URL"));
        String[] user = pg.getUserInfo().split(":");
        HikariConfig hc = new HikariConfig();
        hc.setJdbcUrl("jdbc:postgresql://" + pg.getHost() + ":" + pg.getPort() + pg.getPath());
        hc.setUsername(user[0]); hc.setPassword(user[1]); hc.setMaximumPoolSize(16);
        HikariDataSource ds = new HikariDataSource(hc);
        JedisPoolConfig jc = new JedisPoolConfig(); jc.setMaxTotal(16); jc.setMaxIdle(16);
        JedisPool redis = new JedisPool(jc, URI.create(System.getenv("REDIS_URL")));

        HttpServer s = HttpServer.create(new InetSocketAddress("127.0.0.1", Integer.parseInt(System.getenv("PORT"))), 1024);
        s.setExecutor(Executors.newVirtualThreadPerTaskExecutor());
        route(s, "/json", x -> send(x, 200, new Message("Hello, World!")));
        route(s, "/items", x -> send(x, 200, items));
        route(s, "/orders", x -> {
            Order o;
            try { o = JSON.readValue(x.getRequestBody().readAllBytes(), Order.class); } catch (IOException e) { o = null; }
            if (!valid(o)) { send(x, 422, new Err("invalid")); return; }
            long total = 0;
            for (OrderItem i : o.items) total += (long) i.qty * i.price;
            send(x, 201, new OrderResult(o.customer, o.items.size(), total));
        });
        route(s, "/db/", x -> {
            int id = Integer.parseInt(x.getRequestURI().getPath().substring(4));
            Item item = null;
            try (var c = ds.getConnection();
                 var st = c.prepareStatement("SELECT id, name, price, stock, description FROM items WHERE id = ?")) {
                st.setInt(1, id);
                try (var r = st.executeQuery()) {
                    if (r.next()) item = new Item(r.getInt(1), r.getString(2), r.getInt(3), r.getInt(4), r.getString(5));
                }
            }
            if (item == null) send(x, 404, new Err("not found")); else send(x, 200, item);
        });
        route(s, "/cache/", x -> {
            String v;
            try (var j = redis.getResource()) { v = j.get("item:" + x.getRequestURI().getPath().substring(7)); }
            if (v == null) send(x, 404, new Err("not found")); else send(x, 200, v.getBytes(StandardCharsets.UTF_8));
        });
        s.start();
    }
}
