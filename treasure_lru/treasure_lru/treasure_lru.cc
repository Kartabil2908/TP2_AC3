#include "treasure_lru.h"

#include <algorithm>
#include <cassert>
#include <iostream>
#include <iterator>

treasure_lru::treasure_lru(CACHE* cache)
    : replacement(cache), num_way(cache->NUM_WAY),
      last_used_cycles(static_cast<std::size_t>(cache->NUM_SET) * cache->NUM_WAY, 0),
      filling_domains(last_used_cycles.size(), 0)
{
}

std::size_t treasure_lru::slot(long set, long way) const
{
  assert(set >= 0 && way >= 0 && way < num_way);
  return static_cast<std::size_t>(set * num_way + way);
}

std::uint64_t treasure_lru::block_key(champsim::address address) const
{
  return address.slice_upper(intern_->OFFSET_BITS).to<std::uint64_t>();
}

long treasure_lru::find_victim(std::uint32_t, std::uint64_t, long set, const champsim::cache_block*,
                              champsim::address, champsim::address, access_type)
{
  auto begin = std::next(std::begin(last_used_cycles), set * num_way);
  auto end = std::next(begin, num_way);
  auto victim = std::min_element(begin, end);
  assert(begin <= victim && victim < end);
  return std::distance(begin, victim);
}

void treasure_lru::replacement_cache_fill(std::uint32_t triggering_cpu, long set, long way, champsim::address full_addr,
                                         champsim::address, champsim::address victim_addr, access_type)
{
  const auto index = slot(set, way);
  // ChampSim calls this after a successful writeback, before replacing the old block.
  if (intern_->block.at(index).valid) {
    if (treasure_poc::is_cross_domain_eviction(filling_domains.at(index), triggering_cpu)) {
      ++cross_domain_evictions;
      overwrites += treasure.insert(block_key(victim_addr), filling_domains.at(index));
      ++insertions;
    } else {
      ++same_domain_evictions;
    }
  }
  // A refilled block is no longer exclusively represented by the shadow buffer.
  treasure.erase(block_key(full_addr));
  filling_domains.at(index) = triggering_cpu;
  last_used_cycles.at(index) = cycle++;
}

void treasure_lru::update_replacement_state(std::uint32_t triggering_cpu, long set, long way, champsim::address full_addr,
                                           champsim::address, champsim::address, access_type type, std::uint8_t hit)
{
  if (hit && type != access_type::WRITE)
    last_used_cycles.at(slot(set, way)) = cycle++;

  // These are demand-miss tag checks, not accepted misses or effective cache hits.
  if (!hit && (type == access_type::LOAD || type == access_type::RFO)) {
    ++demand_miss_checks;
    const auto result = treasure.lookup(block_key(full_addr), triggering_cpu);
    candidate_hits += result == treasure_poc::match::same_domain;
    other_domain_matches += result == treasure_poc::match::other_domain;
  }
}

void treasure_lru::replacement_final_stats()
{
  std::cout << "[TREASURE-LRU] cache=" << intern_->NAME
            << " scope=warmup_plus_simulation capacity=" << treasure_poc::buffer::capacity
            << " occupancy=" << treasure.size() << " insertions=" << insertions << " overwrites=" << overwrites
            << " cross_domain_evictions=" << cross_domain_evictions << " same_domain_evictions=" << same_domain_evictions
            << " demand_miss_checks=" << demand_miss_checks << " candidate_hits=" << candidate_hits
            << " other_domain_matches=" << other_domain_matches << '\n';
}
