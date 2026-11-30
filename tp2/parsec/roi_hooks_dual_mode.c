/* Native and gem5 execute the exact same x264 ELF. Only the marker switch
 * differs in the environment, so executable layout cannot bias validation. */
#include <stdio.h>
#include <stdlib.h>
#include "hooks.h"
#include <gem5/m5ops.h>
static int running_in_gem5;
void __parsec_bench_begin(enum __parsec_benchmark benchmark)
{
    const char *value = getenv("TP2_GEM5_RUN");
    running_in_gem5 = value && value[0] == '1';
    printf("[TP2 PARSEC] benchmark=%d\n", (int)benchmark);
    fflush(stdout);
}
void __parsec_bench_end(void) { puts("[TP2 PARSEC] completed"); }
void __parsec_roi_begin(void)
{
    puts("[TP2 PARSEC] ROI begin");
    fflush(stdout);
    if (running_in_gem5) m5_work_begin(0, 0);
}
void __parsec_roi_end(void)
{
    if (running_in_gem5) m5_work_end(0, 0);
    puts("[TP2 PARSEC] ROI end");
    fflush(stdout);
}
