#ifndef GEM5_TREASURE_DOMAIN_HH
#define GEM5_TREASURE_DOMAIN_HH

#include <cstdint>
#include <limits>
#include <string>
#include <vector>

namespace gem5
{
namespace replacement_policy
{
inline constexpr std::uint32_t UnknownTreasureDomain =
    std::numeric_limits<std::uint32_t>::max();

inline std::uint32_t
treasureDomainForName(const std::string& name,
                     const std::vector<std::string>& prefixes)
{
    for (std::size_t i = 0; i < prefixes.size(); ++i) {
        const auto& prefix = prefixes[i];
        if (!prefix.empty() && name.compare(0, prefix.size(), prefix) == 0 &&
            (name.size() == prefix.size() || name[prefix.size()] == '.')) {
            return static_cast<std::uint32_t>(i);
        }
    }
    return UnknownTreasureDomain;
}
} // namespace replacement_policy
} // namespace gem5

#endif
