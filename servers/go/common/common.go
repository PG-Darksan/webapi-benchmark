package common

import (
	"context"
	"encoding/json"
	"os"
	"path/filepath"
	"regexp"
	"unicode/utf8"

	"github.com/jackc/pgx/v5/pgxpool"
	"github.com/redis/go-redis/v9"
)

type Item struct {
	ID          int    `json:"id"`
	Name        string `json:"name"`
	Price       int    `json:"price"`
	Stock       int    `json:"stock"`
	Description string `json:"description"`
}

type OrderItem struct {
	Sku   string `json:"sku" binding:"required"`
	Qty   int    `json:"qty" binding:"min=1,max=1000"`
	Price *int   `json:"price" binding:"required,min=0,max=10000000"`
}

type Order struct {
	Customer string      `json:"customer" binding:"required,max=100"`
	Email    string      `json:"email" binding:"required,simpleemail"`
	Items    []OrderItem `json:"items" binding:"required,min=1,max=100,dive"`
}

type OrderResult struct {
	Customer string `json:"customer"`
	Count    int    `json:"count"`
	Total    int    `json:"total"`
}

type Message struct {
	Message string `json:"message"`
}

type Error struct {
	Error string `json:"error"`
}

var Email = regexp.MustCompile(`^[^@\s]+@[^@\s]+$`)

func (o *Order) Valid() bool {
	n := utf8.RuneCountInString(o.Customer)
	if n < 1 || n > 100 || !Email.MatchString(o.Email) || len(o.Items) < 1 || len(o.Items) > 100 {
		return false
	}
	for _, i := range o.Items {
		if i.Sku == "" || i.Qty < 1 || i.Qty > 1000 || i.Price == nil || *i.Price < 0 || *i.Price > 10_000_000 {
			return false
		}
	}
	return true
}

func (o *Order) Result() OrderResult {
	t := 0
	for _, i := range o.Items {
		t += i.Qty * *i.Price
	}
	return OrderResult{o.Customer, len(o.Items), t}
}

type Store struct {
	Items []Item
	PG    *pgxpool.Pool
	Redis *redis.Client
}

func must[T any](v T, err error) T {
	if err != nil {
		panic(err)
	}
	return v
}

func Open() *Store {
	s := &Store{}
	raw := must(os.ReadFile(filepath.Join(os.Getenv("SHARED_DIR"), "items.json")))
	if err := json.Unmarshal(raw, &s.Items); err != nil {
		panic(err)
	}
	cfg := must(pgxpool.ParseConfig(os.Getenv("DATABASE_URL")))
	cfg.MaxConns = 16
	s.PG = must(pgxpool.NewWithConfig(context.Background(), cfg))
	opt := must(redis.ParseURL(os.Getenv("REDIS_URL")))
	opt.PoolSize = 16
	s.Redis = redis.NewClient(opt)
	return s
}

func (s *Store) DBItem(ctx context.Context, id int) (Item, error) {
	var i Item
	err := s.PG.QueryRow(ctx, "SELECT id, name, price, stock, description FROM items WHERE id = $1", id).
		Scan(&i.ID, &i.Name, &i.Price, &i.Stock, &i.Description)
	return i, err
}

func (s *Store) CacheItem(ctx context.Context, id string) ([]byte, error) {
	return s.Redis.Get(ctx, "item:"+id).Bytes()
}

func Addr() string { return "127.0.0.1:" + os.Getenv("PORT") }
