package bench;

import jakarta.validation.Valid;
import jakarta.validation.constraints.*;
import java.io.File;
import java.util.List;
import java.util.Map;
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.http.*;
import org.springframework.http.converter.HttpMessageNotReadableException;
import org.springframework.jdbc.core.simple.JdbcClient;
import org.springframework.web.bind.MethodArgumentNotValidException;
import org.springframework.web.bind.annotation.*;
import tools.jackson.core.type.TypeReference;
import tools.jackson.databind.json.JsonMapper;

@SpringBootApplication
@RestController
@RestControllerAdvice
public class App {
    public record Item(int id, String name, int price, int stock, String description) {}
    public record OrderItem(@NotEmpty String sku, @NotNull @Min(1) @Max(1000) Integer qty,
                            @NotNull @Min(0) @Max(10_000_000) Integer price) {}
    public record Order(@NotEmpty @Size(max = 100) String customer,
                        @NotNull @Pattern(regexp = "^[^@\\s]+@[^@\\s]+$") String email,
                        @NotNull @Size(min = 1, max = 100) List<@Valid @NotNull OrderItem> items) {}
    public record OrderResult(String customer, int count, long total) {}
    public record Message(String message) {}

    private final List<Item> items;
    private final JdbcClient db;
    private final StringRedisTemplate redis;

    App(JsonMapper json, JdbcClient db, StringRedisTemplate redis) {
        this.items = json.readValue(new File(System.getenv("SHARED_DIR"), "items.json"), new TypeReference<List<Item>>() {});
        this.db = db;
        this.redis = redis;
    }

    @GetMapping("/json") Message hello() { return new Message("Hello, World!"); }
    @GetMapping("/items") List<Item> items() { return items; }

    @PostMapping("/orders") @ResponseStatus(HttpStatus.CREATED)
    OrderResult orders(@Valid @RequestBody Order o) {
        long total = 0;
        for (OrderItem i : o.items()) total += (long) i.qty() * i.price();
        return new OrderResult(o.customer(), o.items().size(), total);
    }

    @GetMapping("/db/{id}") ResponseEntity<?> db(@PathVariable int id) {
        return db.sql("SELECT id, name, price, stock, description FROM items WHERE id = ?").param(id)
                .query((r, n) -> new Item(r.getInt(1), r.getString(2), r.getInt(3), r.getInt(4), r.getString(5)))
                .optional().<ResponseEntity<?>>map(ResponseEntity::ok).orElseGet(App::notFound);
    }

    @GetMapping("/cache/{id}") ResponseEntity<?> cache(@PathVariable String id) {
        String v = redis.opsForValue().get("item:" + id);
        return v == null ? notFound() : ResponseEntity.ok().contentType(MediaType.APPLICATION_JSON).body(v);
    }

    static ResponseEntity<?> notFound() { return ResponseEntity.status(404).body(Map.of("error", "not found")); }

    @ExceptionHandler({MethodArgumentNotValidException.class, HttpMessageNotReadableException.class})
    ResponseEntity<?> invalid(Exception e) { return ResponseEntity.status(422).body(Map.of("error", "invalid")); }

    public static void main(String[] args) { SpringApplication.run(App.class, args); }
}
