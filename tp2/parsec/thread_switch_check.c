#define _GNU_SOURCE
#include <pthread.h>
#include <stdint.h>
#include <stdio.h>
#ifdef TP2_GEM5
#include <gem5/m5ops.h>
#endif
static pthread_barrier_t barrier;
static __thread volatile uint64_t local_token;
static uint64_t result[2];
static void *worker(void *pointer)
{
    const uintptr_t index = (uintptr_t)pointer;
    local_token = index ? 73 : 42;
    pthread_barrier_wait(&barrier);
    uint64_t sum = 0;
    for (uint64_t i = 0; i < 200000; ++i)
        sum += i ^ local_token;
    result[index] = sum;
    return NULL;
}
int main(void)
{
    pthread_t threads[2];
    if (pthread_barrier_init(&barrier, NULL, 3)) return 1;
    for (uintptr_t i = 0; i < 2; ++i)
        if (pthread_create(&threads[i], NULL, worker, (void *)i)) return 2;
#ifdef TP2_GEM5
    m5_work_begin(0, 0);
#endif
    pthread_barrier_wait(&barrier);
    for (int i = 0; i < 2; ++i)
        if (pthread_join(threads[i], NULL)) return 3;
#ifdef TP2_GEM5
    m5_work_end(0, 0);
#endif
    printf("THREAD_TLS_CHECK %llu %llu\n", (unsigned long long)result[0],
           (unsigned long long)result[1]);
    return 0;
}
