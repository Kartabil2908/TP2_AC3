#include <errno.h>
#include <inttypes.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#if defined(GEM5_M5OPS)
#include <gem5/m5ops.h>
#endif

#define REGION_BYTES (2U * 1024U * 1024U)
#define TARGET_LINES 16U
#define TARGET_OFFSET 0x1F800U
#define TARGET_STRIDE 0x20000U

int main(int argc, char **argv)
{
    uint64_t iterations = 1000000;
    uint64_t checksum = 0;
    if (argc > 2) {
        fprintf(stderr, "Usage: %s [positive iterations]\n", argv[0]);
        return EXIT_FAILURE;
    }
    if (argc == 2) {
        char *end = NULL;
        errno = 0;
        const unsigned long long value = strtoull(argv[1], &end, 10);
        if (errno || argv[1][0] == '-' || end == argv[1] || *end || value == 0) {
            fputs("Iterations must be a positive integer.\n", stderr);
            return EXIT_FAILURE;
        }
        iterations = (uint64_t)value;
    }

#if defined(GEM5_M5OPS)
    volatile uint64_t *data = (volatile uint64_t *)(uintptr_t)UINT64_C(0x40000000);
#else
    void *allocation = calloc(1, REGION_BYTES);
    if (allocation == NULL) {
        perror("calloc");
        return EXIT_FAILURE;
    }
    volatile uint64_t *data = allocation;
#endif
    for (size_t line = 0; line < TARGET_LINES; ++line)
        data[(TARGET_OFFSET + line * TARGET_STRIDE) / sizeof(uint64_t)] = line + 1;

#if defined(GEM5_M5OPS)
    m5_work_begin(0, 0);
#endif
    for (uint64_t iteration = 0; iteration < iterations; ++iteration) {
        for (size_t line = 0; line < TARGET_LINES; ++line)
            checksum += data[(TARGET_OFFSET + line * TARGET_STRIDE) / sizeof(uint64_t)];
    }
#if defined(GEM5_M5OPS)
    m5_work_end(0, 0);
#endif
    printf("lines=%u iterations=%" PRIu64 " checksum=%" PRIu64 "\n",
           TARGET_LINES, iterations, checksum);
#if !defined(GEM5_M5OPS)
    free(allocation);
#endif
    return EXIT_SUCCESS;
}
