#include <inttypes.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#if defined(GEM5_M5OPS)
#include <gem5/m5ops.h>
#endif

#define REGION_BASE UINT64_C(0x40000000)
#define L1_STRIDE   0x2000U   /* 8 KiB: same L1D set, different L2 sets */
#define LLC_STRIDE  0x20000U  /* 128 KiB: same L1D and L2 set */
#define L1_WAYS     8U
#define L2_WAYS     16U

static inline uint64_t rdtsc_ordered(void) {
    uint32_t lo, hi;
    __asm__ __volatile__("lfence; rdtsc; lfence" : "=a"(lo), "=d"(hi) :: "memory");
    return ((uint64_t)hi << 32) | lo;
}

static uint64_t time_read(volatile uint64_t *p, uint64_t *val_out) {
    uint64_t t0 = rdtsc_ordered();
    uint64_t v = *p;
    uint64_t t1 = rdtsc_ordered();
    *val_out = v;
    return t1 - t0;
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
        fprintf(stderr, "Usage: %s <role: 0=probe, 1=evictor>\n", argv[0]);
        return 1;
    }
    int role = atoi(argv[1]);
    volatile uint8_t *base = (volatile uint8_t *)(uintptr_t)REGION_BASE;
    volatile uint64_t sink = 0;

    volatile uint64_t *llc_line = (volatile uint64_t *)(base + 0x1000);
    volatile uint64_t *buf_line = (volatile uint64_t *)(base + 0x1040);
    volatile uint64_t *mem_line = (volatile uint64_t *)(base + 0x1080);

    if (role == 0) {
        *llc_line = UINT64_C(0x1111222233334444);
        *buf_line = UINT64_C(0x5555666677778888);
        *mem_line = UINT64_C(0x9999AAAABBBBCCCC);
        /* Evict mem_line from L1D only so CPU1's L2 eviction gets ACK_NOTEXIST */
        for (size_t k = 1; k <= L1_WAYS; ++k) {
            volatile uint64_t *p = (volatile uint64_t *)(base + 0x1080 + k * L1_STRIDE);
            sink += *p;
        }
    } else {
        for (size_t k = 0; k < L2_WAYS; ++k) {
            volatile uint64_t *p1 = (volatile uint64_t *)(base + 0x1040 + k * LLC_STRIDE);
            volatile uint64_t *p2 = (volatile uint64_t *)(base + 0x1080 + k * LLC_STRIDE);
            *p1 = k + 1;
            *p2 = k + 1;
        }
    }

#if defined(GEM5_M5OPS)
    m5_work_begin(0, 0);
#endif

    if (role == 0) {
        /* Wait for CPU1 to evict buf_line (L1D+L2 -> buffer) and mem_line (L2 -> DRAM) */
        spin_delay(&sink, 20000);

        /* 1. Prepare llc_line: touch it, then evict from L1D only */
        sink += *llc_line;
        for (size_t k = 1; k <= L1_WAYS; ++k) {
            volatile uint64_t *p = (volatile uint64_t *)(base + 0x1000 + k * L1_STRIDE);
            sink += *p;
        }

        uint64_t v_llc = 0, v_buf = 0, v_mem = 0;
        uint64_t c_llc = time_read(llc_line, &v_llc);
        uint64_t c_buf = time_read(buf_line, &v_buf);
        uint64_t c_mem = time_read(mem_line, &v_mem);

        int ok = (v_llc == UINT64_C(0x1111222233334444)) &&
                 (v_buf == UINT64_C(0x5555666677778888)) &&
                 (v_mem == UINT64_C(0x9999AAAABBBBCCCC));

        printf("TIMING_RESULT ok=%d llc_cycles=%" PRIu64 " buf_cycles=%" PRIu64 " mem_cycles=%" PRIu64 "\n",
               ok, c_llc, c_buf, c_mem);
#if defined(GEM5_M5OPS)
        m5_work_end(0, 0);
#endif
        return ok ? 0 : 1;
    } else {
        uint64_t sum = 0;
        for (int round = 0; round < 30; ++round) {
            for (size_t k = 0; k < L2_WAYS; ++k) {
                volatile uint64_t *p1 = (volatile uint64_t *)(base + 0x1040 + k * LLC_STRIDE);
                volatile uint64_t *p2 = (volatile uint64_t *)(base + 0x1080 + k * LLC_STRIDE);
                sum += *p1 + *p2;
            }
        }
        printf("CPU1_TIMING_EVICTOR sum=%" PRIu64 "\n", sum);
#if defined(GEM5_M5OPS)
        m5_work_end(0, 0);
#endif
        return 0;
    }
}
