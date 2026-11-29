#ifndef TREASURE_LRU_H
#define TREASURE_LRU_H

#include <cstddef>
#include <cstdint>
#include <vector>
#include "cache.h"
#include "modules.h"
#include "treasure_buffer.h"

class treasure_lru : public champsim::modules::replacement
{
  long num_way;
  std::vector<std::uint64_t> last_used_cycles;
  std::vector<std::uint32_t> filling_domains;
  std::uint64_t cycle = 0;
  treasure_poc::buffer treasure;
  std::uint64_t insertions = 0;
  std::uint64_t overwrites = 0;
  std::uint64_t cross_domain_evictions = 0;
  std::uint64_t same_domain_evictions = 0;
  std::uint64_t demand_miss_checks = 0;
  std::uint64_t candidate_hits = 0;
  std::uint64_t other_domain_matches = 0;

  std::size_t slot(long set, long way) const;
  std::uint64_t block_key(champsim::address address) const;

public:
  explicit treasure_lru(CACHE* cache);
  long find_victim(std::uint32_t triggering_cpu, std::uint64_t instr_id, long set, const champsim::cache_block* current_set,
                   champsim::address ip, champsim::address full_addr, access_type type);
  void replacement_cache_fill(std::uint32_t triggering_cpu, long set, long way, champsim::address full_addr,
                              champsim::address ip, champsim::address victim_addr, access_type type);
  void update_replacement_state(std::uint32_t triggering_cpu, long set, long way, champsim::address full_addr,
                                champsim::address ip, champsim::address victim_addr, access_type type, std::uint8_t hit);
  void replacement_final_stats();
};

#endif
