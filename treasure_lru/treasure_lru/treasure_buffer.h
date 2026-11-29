#ifndef TREASURE_LRU_BUFFER_H
#define TREASURE_LRU_BUFFER_H

#include <array>
#include <cstddef>
#include <cstdint>

namespace treasure_poc
{
enum class match { absent, same_domain, other_domain };

constexpr bool is_cross_domain_eviction(std::uint32_t owner, std::uint32_t requester) noexcept
{
  return owner != requester;
}

class buffer
{
  struct entry {
    std::uint64_t block = 0;
    std::uint32_t domain = 0;
    bool valid = false;
  };
  std::array<entry, 16> entries{};
  std::size_t next = 0;

public:
  static constexpr std::size_t capacity = 16;

  match lookup(std::uint64_t block, std::uint32_t domain) const
  {
    bool other = false;
    for (const auto& e : entries) {
      if (e.valid && e.block == block) {
        if (e.domain == domain)
          return match::same_domain;
        other = true;
      }
    }
    return other ? match::other_domain : match::absent;
  }

  bool insert(std::uint64_t block, std::uint32_t domain)
  {
    if (lookup(block, domain) == match::same_domain)
      return false;
    const bool overwritten = entries[next].valid;
    entries[next] = entry{block, domain, true};
    next = (next + 1) % capacity;
    return overwritten;
  }

  void erase(std::uint64_t block)
  {
    for (auto& e : entries)
      if (e.valid && e.block == block)
        e.valid = false;
  }

  std::size_t size() const
  {
    std::size_t count = 0;
    for (const auto& e : entries)
      count += e.valid;
    return count;
  }
};
} // namespace treasure_poc

#endif
