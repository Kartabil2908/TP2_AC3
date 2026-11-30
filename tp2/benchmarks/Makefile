CC ?= cc
CFLAGS ?= -O2 -std=c11 -Wall -Wextra -Werror -pedantic
M5_INCLUDE ?=
M5_LIB ?=

.PHONY: all clean

all: matrix_stride domain_collision

matrix_stride: matrix_stride.c
	$(CC) $(CFLAGS) $< -o $@

matrix_stride_gem5: matrix_stride.c
	$(CC) $(CFLAGS) -static -DGEM5_M5OPS $(M5_INCLUDE) $< \
		$(M5_LIB) -o $@

domain_collision: domain_collision.c
	$(CC) $(CFLAGS) $< -o $@

domain_collision_gem5: domain_collision.c
	$(CC) $(CFLAGS) -static -DGEM5_M5OPS $(M5_INCLUDE) $< \
		$(M5_LIB) -o $@

clean:
	rm -f matrix_stride matrix_stride_gem5 domain_collision domain_collision_gem5
