#include <errno.h>
#include <inttypes.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#if defined(GEM5_M5OPS)
#include <gem5/m5ops.h>
#endif

static int parse_size(const char *text, size_t *value)
{
    char *end = NULL;
    unsigned long long parsed;

    if (text[0] == '\0' || text[0] == '-')
        return 0;

    errno = 0;
    parsed = strtoull(text, &end, 10);
    if (errno != 0 || end == text || *end != '\0' || parsed == 0 ||
        parsed > SIZE_MAX)
        return 0;

    *value = (size_t)parsed;
    return 1;
}

int main(int argc, char **argv)
{
    size_t rows = 1024;
    size_t columns = 2048;
    size_t stride = 1;
    size_t repeats = 8;
    size_t elements;
    size_t bytes;
    uint64_t *matrix;
    uint64_t checksum = 0;
    size_t warmup_elements;

    if (argc > 5) {
        fprintf(stderr, "Usage: %s [rows [columns [stride [repeats]]]]\n",
                argv[0]);
        return EXIT_FAILURE;
    }

    if ((argc > 1 && !parse_size(argv[1], &rows)) ||
        (argc > 2 && !parse_size(argv[2], &columns)) ||
        (argc > 3 && !parse_size(argv[3], &stride)) ||
        (argc > 4 && !parse_size(argv[4], &repeats))) {
        fputs("All arguments must be positive integers.\n", stderr);
        return EXIT_FAILURE;
    }

    if (rows > SIZE_MAX / columns) {
        fputs("Matrix dimensions overflow size_t.\n", stderr);
        return EXIT_FAILURE;
    }
    elements = rows * columns;
    if (elements > SIZE_MAX / sizeof(*matrix)) {
        fputs("Matrix allocation size overflows size_t.\n", stderr);
        return EXIT_FAILURE;
    }
    bytes = elements * sizeof(*matrix);

    matrix = malloc(bytes);
    if (matrix == NULL) {
        perror("malloc");
        return EXIT_FAILURE;
    }

    for (size_t i = 0; i < elements; ++i)
        matrix[i] = (uint64_t)(i % 104729U);

#if defined(GEM5_M5OPS)
    m5_reset_stats(0, 0);
#endif

    warmup_elements = elements < 4096 ? elements : 4096;
    for (size_t i = 0; i < warmup_elements; ++i)
        checksum += matrix[i];

#if defined(GEM5_M5OPS)
    m5_reset_stats(0, 0);
#endif

    for (size_t repeat = 0; repeat < repeats; ++repeat) {
        for (size_t row = 0; row < rows; ++row) {
            const size_t row_start = row * columns;
            for (size_t column = 0; column < columns; column += stride)
                checksum += matrix[row_start + column];
        }
    }

#if defined(GEM5_M5OPS)
    m5_dump_stats(0, 0);
#endif

    printf("rows=%zu columns=%zu stride=%zu repeats=%zu bytes=%zu checksum=%"
           PRIu64 "\n",
           rows, columns, stride, repeats, bytes, checksum);
    free(matrix);
    return EXIT_SUCCESS;
}
