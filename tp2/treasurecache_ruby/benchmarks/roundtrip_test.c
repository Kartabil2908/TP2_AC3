#include <inttypes.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#if defined(GEM5_M5OPS)
#include <gem5/m5ops.h>
#endif

#define REGION_BASE UINT64_C(0x40000000)
#define SET_OFFSET  0x1000U
#define LLC_STRIDE  0x20000U
#define L2_WAYS     16U

static inline uint64_t rdtsc_ordered(void) {
    uint32_t lo, hi;
    __asm__ __volatile__("lfence; rdtsc; lfence" : "=a"(lo), "=d"(hi) :: "memory");
    return ((uint64_t)hi << 32) | lo;
}

static void write_pattern(volatile uint64_t *line, uint64_t seed) {
    for (size_t w = 0; w < 8; ++w)
        line[w] = seed ^ (UINT64_C(0x9E3779B97F4A7C15) * (w + 1));
}

static int verify_pattern(volatile uint64_t *line, uint64_t seed, const char *label) {
    for (size_t w = 0; w < 8; ++w) {
        uint64_t expected = seed ^ (UINT64_C(0x9E3779B97F4A7C15) * (w + 1));
        uint64_t got = line[w];
        if (got != expected) {
            fprintf(stderr, "FAIL %s word %zu: expected %#" PRIx64 " got %#" PRIx64 "\n",
                    label, w, expected, got);
            return 1;
        }
    }
    return 0;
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
    if (argc != 2) {
        fprintf(stderr, "Usage: %s <role: 0=victim, 1=evictor>\n", argv[0]);
        return 1;
    }
    int role = atoi(argv[1]);
    volatile uint8_t *base = (volatile uint8_t *)(uintptr_t)REGION_BASE;
    volatile uint64_t *victim_line = (volatile uint64_t *)(base + SET_OFFSET);
    volatile uint64_t *cold_line = (volatile uint64_t *)(base + SET_OFFSET + 0x400);
    volatile uint64_t sink = 0;

    if (role == 0) {
        // Initialize victim line with v1 and cold line with known value before ROI
        write_pattern(victim_line, UINT64_C(0xCAFEBABE00000001));
        write_pattern(cold_line, UINT64_C(0xDEADFACE00000099));
    } else {
        // Touch 16 conflicting lines in the same LLC set
        for (size_t i = 0; i < L2_WAYS; ++i) {
            volatile uint64_t *p = (volatile uint64_t *)(base + SET_OFFSET + i * LLC_STRIDE);
            *p = i + 1;
        }
    }

#if defined(GEM5_M5OPS)
    m5_work_begin(0, 0);
#endif

    if (role == 0) {
        int errs = 0;
        // Phase 1: keep victim_line in L1/L2, let CPU1 evict it from L2
        errs += verify_pattern(victim_line, UINT64_C(0xCAFEBABE00000001), "pre_evict_v1");
        spin_delay(&sink, 20000);

        // Reload victim_line (should be served by TreasureBuffer if enabled)
        uint64_t t0 = rdtsc_ordered();
        errs += verify_pattern(victim_line, UINT64_C(0xCAFEBABE00000001), "post_evict_v1");
        uint64_t t1 = rdtsc_ordered();

        // Phase 2: dirty overwrite test - modify victim_line to v2
        write_pattern(victim_line, UINT64_C(0x123456789ABCDEF0));
        spin_delay(&sink, 20000);

        // Reload victim_line again (must return v2, never stale v1)
        uint64_t t2 = rdtsc_ordered();
        errs += verify_pattern(victim_line, UINT64_C(0x123456789ABCDEF0), "post_overwrite_v2");
        uint64_t t3 = rdtsc_ordered();

        // Read cold_line (never accessed in ROI, in different set -> memory or LLC)
        uint64_t t4 = rdtsc_ordered();
        errs += verify_pattern(cold_line, UINT64_C(0xDEADFACE00000099), "cold_line");
        uint64_t t5 = rdtsc_ordered();

        printf("CPU0_ROUNDTRIP errs=%d reload1_cycles=%" PRIu64 " reload2_cycles=%" PRIu64 " cold_cycles=%" PRIu64 "\n",
               errs, t1 - t0, t3 - t2, t5 - t4);
#if defined(GEM5_M5OPS)
        m5_work_end(0, 0);
#endif
        return errs ? 1 : 0;
    } else {
        uint64_t sum = 0;
        for (int round = 0; round < 200; ++round) {
            for (size_t i = 0; i < L2_WAYS; ++i) {
                volatile uint64_t *p = (volatile uint64_t *)(base + SET_OFFSET + i * LLC_STRIDE);
                sum += *p;
            }
        }
        printf("CPU1_EVICTOR sum=%" PRIu64 "\n", sum);
#if defined(GEM5_M5OPS)
        m5_work_end(0, 0);
#endif
        return 0;
    }
}
