#ifndef GEM5_TREASURE_BUFFER_HH
#define GEM5_TREASURE_BUFFER_HH

#include <array>
#include <cstddef>
#include <cstdint>

namespace gem5
{
namespace replacement_policy
{

class TreasureBuffer
{
  public:
    static constexpr std::size_t Capacity = 16;
    enum class Match { Absent, SameDomain, OtherDomain };

    struct InsertResult
    {
        bool inserted;
        bool overwritten;
    };

  private:
    struct Entry
    {
        std::uint64_t block = 0;
        std::uint32_t domain = 0;
        bool valid = false;
    };

    std::array<Entry, Capacity> entries{};
    std::size_t next = 0;

  public:
    Match lookup(std::uint64_t block, std::uint32_t domain) const
    {
        bool other_domain = false;
        for (const auto& entry : entries) {
            if (entry.valid && entry.block == block) {
                if (entry.domain == domain)
                    return Match::SameDomain;
                other_domain = true;
            }
        }
        return other_domain ? Match::OtherDomain : Match::Absent;
    }

    InsertResult insert(std::uint64_t block, std::uint32_t domain)
    {
        if (lookup(block, domain) == Match::SameDomain)
            return {false, false};

        const bool overwritten = entries[next].valid;
        entries[next] = Entry{block, domain, true};
        next = (next + 1) % Capacity;
        return {true, overwritten};
    }

    void erase(std::uint64_t block)
    {
        for (auto& entry : entries) {
            if (entry.valid && entry.block == block)
                entry.valid = false;
        }
    }

    std::size_t size() const
    {
        std::size_t count = 0;
        for (const auto& entry : entries)
            count += entry.valid;
        return count;
    }
};

} // namespace replacement_policy
} // namespace gem5

#endif // GEM5_TREASURE_BUFFER_HH
