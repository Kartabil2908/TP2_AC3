CC ?= cc
CFLAGS ?= -O2 -std=c11 -Wall -Wextra -Werror -pedantic
M5_INCLUDE ?=
M5_LIB ?=

.PHONY: all clean

all: matrix_stride

matrix_stride: matrix_stride.c
	$(CC) $(CFLAGS) $< -o $@

matrix_stride_gem5: matrix_stride.c
	$(CC) $(CFLAGS) -DGEM5_M5OPS $(M5_INCLUDE) $< \
		$(M5_LIB) -o $@

clean:
	rm -f matrix_stride
