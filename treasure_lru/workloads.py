from collections.abc import Iterator

from .model import Request


def compute_bound(rounds: int, line_size: int = 64) -> Iterator[Request]:
    for _ in range(rounds):
        for block in range(8):
            yield Request(block * line_size, 0)


def memory_intensive(rounds: int, line_size: int = 64) -> Iterator[Request]:
    working_set = 256
    for _ in range(rounds):
        for block in range(working_set):
            yield Request(block * line_size, 0)


def cross_domain_contention(
    rounds: int, sets: int, ways: int, line_size: int = 64
) -> Iterator[Request]:
    for round_index in range(rounds):
        for cache_set in range(sets):
            base = cache_set + round_index * (ways + 1) * sets
            for way in range(ways):
                yield Request((base + way * sets) * line_size, 0)
            yield Request((base + ways * sets) * line_size, 1)
            yield Request(base * line_size, 0)


def get_workloads(rounds: int, sets: int, ways: int, line_size: int):
    if rounds < 1:
        raise ValueError("rounds must be positive")
    return {
        "compute": compute_bound(rounds, line_size),
        "memory": memory_intensive(rounds, line_size),
        "contention": cross_domain_contention(rounds, sets, ways, line_size),
    }
