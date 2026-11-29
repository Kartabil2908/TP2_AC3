from collections import OrderedDict
from dataclasses import asdict, dataclass
from typing import Iterable


@dataclass(frozen=True)
class Request:
    address: int
    domain: int


@dataclass
class SimulationResult:
    policy: str
    requests: int = 0
    llc_hits: int = 0
    llc_misses: int = 0
    candidate_hits: int = 0
    memory_misses: int = 0
    cross_domain_evictions: int = 0
    buffer_insertions: int = 0
    buffer_overwrites: int = 0
    buffer_occupancy: int = 0
    modeled_cycles: int = 0

    @property
    def llc_miss_rate(self) -> float:
        return self.llc_misses / self.requests if self.requests else 0.0

    @property
    def memory_miss_rate(self) -> float:
        return self.memory_misses / self.requests if self.requests else 0.0

    def to_dict(self) -> dict:
        result = asdict(self)
        result["llc_miss_rate"] = self.llc_miss_rate
        result["memory_miss_rate"] = self.memory_miss_rate
        return result


class CacheSimulator:
    """A trace-driven, set-associative LLC and optional FIFO victim buffer."""

    def __init__(
        self,
        *,
        sets: int = 8,
        ways: int = 4,
        line_size: int = 64,
        buffer_capacity: int = 16,
        llc_hit_cycles: int = 12,
        memory_cycles: int = 180,
        treasure_enabled: bool = True,
    ) -> None:
        if sets < 1 or ways < 1 or line_size < 1:
            raise ValueError("sets, ways, and line_size must be positive")
        if buffer_capacity < 0:
            raise ValueError("buffer_capacity cannot be negative")
        if llc_hit_cycles < 0 or memory_cycles < llc_hit_cycles:
            raise ValueError("latencies must be non-negative and memory >= LLC")

        self.sets = sets
        self.ways = ways
        self.line_size = line_size
        self.buffer_capacity = buffer_capacity if treasure_enabled else 0
        self.llc_hit_cycles = llc_hit_cycles
        self.memory_cycles = memory_cycles
        self._cache = [OrderedDict() for _ in range(sets)]
        self._buffer = OrderedDict()
        self.result = SimulationResult(policy="treasure-lru" if treasure_enabled else "lru")

    def access(self, request: Request) -> None:
        if request.address < 0:
            raise ValueError("address cannot be negative")
        if request.domain < 0:
            raise ValueError("domain cannot be negative")

        block = request.address // self.line_size
        cache_set = self._cache[block % self.sets]
        self.result.requests += 1

        if block in cache_set:
            owner = cache_set.pop(block)
            cache_set[block] = owner
            self.result.llc_hits += 1
            self.result.modeled_cycles += self.llc_hit_cycles
            return

        self.result.llc_misses += 1
        treasure_key = (block, request.domain)
        if treasure_key in self._buffer:
            self.result.candidate_hits += 1
            self.result.modeled_cycles += self.llc_hit_cycles
            return

        self.result.memory_misses += 1
        self.result.modeled_cycles += self.memory_cycles

        if len(cache_set) == self.ways:
            victim, owner = cache_set.popitem(last=False)
            if owner != request.domain:
                self.result.cross_domain_evictions += 1
                self._insert_in_buffer(victim, owner)

        cache_set[block] = request.domain
        self.result.buffer_occupancy = len(self._buffer)

    def _insert_in_buffer(self, block: int, domain: int) -> None:
        if self.buffer_capacity == 0:
            return

        key = (block, domain)
        if key in self._buffer:
            del self._buffer[key]
        if len(self._buffer) == self.buffer_capacity:
            self._buffer.popitem(last=False)
            self.result.buffer_overwrites += 1
        self._buffer[key] = None
        self.result.buffer_insertions += 1

    def run(self, requests: Iterable[Request]) -> SimulationResult:
        for request in requests:
            self.access(request)
        self.result.buffer_occupancy = len(self._buffer)
        return self.result
