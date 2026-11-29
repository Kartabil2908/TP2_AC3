/* TP2 adapter for PARSEC's existing ROI hook API.
 * Benchmark algorithms and original marker locations are unchanged.
 * Native builds omit gem5 instructions so outputs can be validated on Linux.
 */
#include <stdio.h>
#include "hooks.h"
#ifdef TP2_GEM5
#include <gem5/m5ops.h>
#endif

void __parsec_bench_begin(enum __parsec_benchmark benchmark)
{
    printf("[TP2 PARSEC] benchmark=%d\n", (int)benchmark);
    fflush(stdout);
}
void __parsec_bench_end(void) { puts("[TP2 PARSEC] completed"); }
void __parsec_roi_begin(void)
{
    puts("[TP2 PARSEC] ROI begin");
    fflush(stdout);
#ifdef TP2_GEM5
    m5_work_begin(0, 0);
#endif
}
void __parsec_roi_end(void)
{
#ifdef TP2_GEM5
    m5_work_end(0, 0);
#endif
    puts("[TP2 PARSEC] ROI end");
    fflush(stdout);
}
