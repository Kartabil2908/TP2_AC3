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
        // Aliases separated by '|' keep one CPU domain across model switches.
        const auto& aliases = prefixes[i];
        std::size_t begin = 0;
        while (begin <= aliases.size()) {
            const auto end = aliases.find('|', begin);
            const auto prefix = aliases.substr(begin,
                end == std::string::npos ? std::string::npos : end - begin);
            if (!prefix.empty() && name.compare(0, prefix.size(), prefix) == 0 &&
                (name.size() == prefix.size() || name[prefix.size()] == '.')) {
                return static_cast<std::uint32_t>(i);
            }
            if (end == std::string::npos)
                break;
            begin = end + 1;
        }
    }
    return UnknownTreasureDomain;
}
} // namespace replacement_policy
} // namespace gem5

#endif
