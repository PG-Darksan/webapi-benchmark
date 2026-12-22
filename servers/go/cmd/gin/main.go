package main

import (
	"errors"
	"log"
	"strconv"

	"bench/common"

	"github.com/gin-gonic/gin"
	"github.com/gin-gonic/gin/binding"
	"github.com/go-playground/validator/v10"
	"github.com/jackc/pgx/v5"
	"github.com/redis/go-redis/v9"
)

func main() {
	s := common.Open()
	gin.SetMode(gin.ReleaseMode)
	binding.Validator.Engine().(*validator.Validate).RegisterValidation("simpleemail", func(f validator.FieldLevel) bool {
		return common.Email.MatchString(f.Field().String())
	})
	r := gin.New()
	r.Use(gin.Recovery())
	r.GET("/json", func(c *gin.Context) { c.JSON(200, common.Message{Message: "Hello, World!"}) })
	r.GET("/items", func(c *gin.Context) { c.JSON(200, s.Items) })
	r.POST("/orders", func(c *gin.Context) {
		var o common.Order
		if c.ShouldBindJSON(&o) != nil {
			c.JSON(422, common.Error{Error: "invalid"})
			return
		}
		c.JSON(201, o.Result())
	})
	r.GET("/db/:id", func(c *gin.Context) {
		id, _ := strconv.Atoi(c.Param("id"))
		i, err := s.DBItem(c.Request.Context(), id)
		if errors.Is(err, pgx.ErrNoRows) {
			c.JSON(404, common.Error{Error: "not found"})
		} else if err != nil {
			c.JSON(500, common.Error{Error: err.Error()})
		} else {
			c.JSON(200, i)
		}
	})
	r.GET("/cache/:id", func(c *gin.Context) {
		b, err := s.CacheItem(c.Request.Context(), c.Param("id"))
		if errors.Is(err, redis.Nil) {
			c.JSON(404, common.Error{Error: "not found"})
		} else if err != nil {
			c.JSON(500, common.Error{Error: err.Error()})
		} else {
			c.Data(200, "application/json", b)
		}
	})
	log.Fatal(r.Run(common.Addr()))
}
