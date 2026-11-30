#include <inttypes.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#if defined(GEM5_M5OPS)
#include <gem5/m5ops.h>
#endif

#define REGION_BASE UINT64_C(0x40000000)
#define L1_STRIDE   0x2000U   /* 8 KiB: same L1D set, different L2 sets */
#define LLC_STRIDE  0x20000U  /* 128 KiB: same L1D and L2 set */
#define L1_WAYS     8U
#define L2_WAYS     16U
#define NUM_TRIALS  20

static inline uint64_t rdtsc_ordered(void) {
    uint32_t lo, hi;
    __asm__ __volatile__("lfence; rdtsc; lfence" : "=a"(lo), "=d"(hi) :: "memory");
    return ((uint64_t)hi << 32) | lo;
}

static void spin_delay(volatile uint64_t *sink, uint64_t iters) {
    uint64_t acc = 0;
    for (uint64_t i = 0; i < iters; ++i) {
        acc += i;
        __asm__ __volatile__("" ::: "memory");
    }
    *sink = acc;
}

int main(int argc, char **argv) {
    if (argc != 3) {
        fprintf(stderr, "Usage: %s <role: 0=victim, 1=observer> <mode: cross_conflict|no_conflict|same_domain>\n", argv[0]);
        return 1;
    }
    int role = atoi(argv[1]);
    const char *mode = argv[2];
    int is_cross = (strcmp(mode, "cross_conflict") == 0);
    int is_nocf  = (strcmp(mode, "no_conflict") == 0);
    int is_same  = (strcmp(mode, "same_domain") == 0);
    if (!is_cross && !is_nocf && !is_same) {
        fprintf(stderr, "Unknown mode: %s\n", mode);
        return 1;
    }

    volatile uint8_t *base = (volatile uint8_t *)(uintptr_t)REGION_BASE;
    volatile uint64_t *monitored = (volatile uint64_t *)(base + 0x1000);
    uint32_t cpu1_offset = is_cross ? 0x1000U : 0x1040U;
    volatile uint64_t sink = 0;

    if (role == 0) {
        *monitored = UINT64_C(0xABCDEF0123456789);
    } else {
        for (size_t k = 0; k < L2_WAYS; ++k) {
            volatile uint64_t *p = (volatile uint64_t *)(base + cpu1_offset + k * LLC_STRIDE);
            *p = k + 1;
        }
    }

#if defined(GEM5_M5OPS)
    m5_work_begin(0, 0);
#endif

    if (role == 0) {
        for (int t = 0; t < NUM_TRIALS; ++t) {
            /* Ensure monitored line is in CPU0 L1D and L2 */
            sink += *monitored;

            if (is_same) {
                /* Same-domain eviction: CPU0 evicts its own line from L2 */
                for (size_t k = 1; k <= L2_WAYS; ++k) {
                    volatile uint64_t *p = (volatile uint64_t *)(base + 0x1000 + k * LLC_STRIDE);
                    sink += *p;
                }
            } else if (is_nocf) {
                /* Control without LLC conflict: evict from L1D only so reload hits LLC */
                for (size_t k = 1; k <= L1_WAYS; ++k) {
                    volatile uint64_t *p = (volatile uint64_t *)(base + 0x1000 + k * L1_STRIDE);
                    sink += *p;
                }
                spin_delay(&sink, 5000);
            } else {
                /* Cross-domain conflict: keep in L1D so CPU1's L2 eviction gets ACK_EXIST */
                spin_delay(&sink, 5000);
            }

            uint64_t t0 = rdtsc_ordered();
            uint64_t val = *monitored;
            uint64_t t1 = rdtsc_ordered();
            if (val != UINT64_C(0xABCDEF0123456789)) {
                fprintf(stderr, "DATA_CORRUPTION trial=%d val=%#" PRIx64 "\n", t, val);
                return 2;
            }
            printf("TRIAL mode=%s idx=%d cycles=%" PRIu64 "\n", mode, t, t1 - t0);
        }
#if defined(GEM5_M5OPS)
        m5_work_end(0, 0);
#endif
        return 0;
    } else {
        uint64_t sum = 0;
        for (int round = 0; round < 1200; ++round) {
            for (size_t k = 0; k < L2_WAYS; ++k) {
                volatile uint64_t *p = (volatile uint64_t *)(base + cpu1_offset + k * LLC_STRIDE);
                sum += *p;
            }
        }
        printf("CPU1_OBSERVER mode=%s sum=%" PRIu64 "\n", mode, sum);
#if defined(GEM5_M5OPS)
        m5_work_end(0, 0);
#endif
        return 0;
    }
}
