package main

import (
	"encoding/json"
	"errors"
	"log"
	"net/http"
	"strconv"

	"bench/common"

	"github.com/jackc/pgx/v5"
	"github.com/redis/go-redis/v9"
)

func send(w http.ResponseWriter, status int, v any) {
	b, err := json.Marshal(v)
	if err != nil {
		http.Error(w, err.Error(), 500)
		return
	}
	raw(w, status, b)
}

func raw(w http.ResponseWriter, status int, b []byte) {
	w.Header().Set("Content-Type", "application/json")
	w.Header().Set("Content-Length", strconv.Itoa(len(b)))
	w.WriteHeader(status)
	w.Write(b)
}

func main() {
	s := common.Open()
	mux := http.NewServeMux()
	mux.HandleFunc("GET /json", func(w http.ResponseWriter, r *http.Request) {
		send(w, 200, common.Message{Message: "Hello, World!"})
	})
	mux.HandleFunc("GET /items", func(w http.ResponseWriter, r *http.Request) { send(w, 200, s.Items) })
	mux.HandleFunc("POST /orders", func(w http.ResponseWriter, r *http.Request) {
		var o common.Order
		if json.NewDecoder(r.Body).Decode(&o) != nil || !o.Valid() {
			send(w, 422, common.Error{Error: "invalid"})
			return
		}
		send(w, 201, o.Result())
	})
	mux.HandleFunc("GET /db/{id}", func(w http.ResponseWriter, r *http.Request) {
		id, _ := strconv.Atoi(r.PathValue("id"))
		i, err := s.DBItem(r.Context(), id)
		if errors.Is(err, pgx.ErrNoRows) {
			send(w, 404, common.Error{Error: "not found"})
		} else if err != nil {
			send(w, 500, common.Error{Error: err.Error()})
		} else {
			send(w, 200, i)
		}
	})
	mux.HandleFunc("GET /cache/{id}", func(w http.ResponseWriter, r *http.Request) {
		b, err := s.CacheItem(r.Context(), r.PathValue("id"))
		if errors.Is(err, redis.Nil) {
			send(w, 404, common.Error{Error: "not found"})
		} else if err != nil {
			send(w, 500, common.Error{Error: err.Error()})
		} else {
			raw(w, 200, b)
		}
	})
	log.Fatal(http.ListenAndServe(common.Addr(), mux))
}
