#ifndef __MEM_CACHE_REPLACEMENT_POLICIES_TREASURE_LRU_RP_HH__
#define __MEM_CACHE_REPLACEMENT_POLICIES_TREASURE_LRU_RP_HH__

#include "base/statistics.hh"
#include "mem/cache/replacement_policies/base.hh"
#include "mem/cache/replacement_policies/treasure_buffer.hh"
#include "mem/cache/replacement_policies/treasure_domain.hh"

namespace gem5
{

struct TreasureLRURPParams;
class System;
namespace replacement_policy
{
class TreasureLRU;
}

struct TreasureLRUStats : public statistics::Group
{
    statistics::Scalar crossDomainEvictions;
    statistics::Scalar sameDomainEvictions;
    statistics::Scalar bufferInsertions;
    statistics::Scalar bufferOverwrites;
    statistics::Scalar demandMissChecks;
    statistics::Scalar candidateHits;
    statistics::Scalar otherDomainMatches;
    statistics::Scalar unknownDomainEvictions;
    statistics::Scalar unknownDomainMissChecks;

    explicit TreasureLRUStats(replacement_policy::TreasureLRU *parent);
};

namespace replacement_policy
{

class TreasureLRU : public Base
{
  private:
    struct TreasureReplData : ReplacementData
    {
        Tick lastTouchTick = 0;
        Addr blockAddress = 0;
        std::uint32_t owner = UnknownTreasureDomain;
        bool hasLine = false;
        bool pendingEviction = false;
    };

    const unsigned blockSize;
    System *const system;
    const std::vector<std::string> domainPrefixes;
    TreasureBuffer buffer;
    TreasureLRUStats policyStats;

    Addr alignAddress(Addr address) const;
    std::uint32_t domainFor(const PacketPtr pkt) const;
    void eraseBufferedBlock(Addr address);

  public:
    using Params = TreasureLRURPParams;
    explicit TreasureLRU(const Params& params);
    ~TreasureLRU() override = default;

    void invalidate(const std::shared_ptr<ReplacementData>& replacement_data)
        override;
    void touch(const std::shared_ptr<ReplacementData>& replacement_data) const
        override;
    void touch(const std::shared_ptr<ReplacementData>& replacement_data,
               const PacketPtr pkt) override;
    void reset(const std::shared_ptr<ReplacementData>& replacement_data) const
        override;
    void reset(const std::shared_ptr<ReplacementData>& replacement_data,
               const PacketPtr pkt) override;
    void notifyMiss(const PacketPtr pkt) override;
    ReplaceableEntry* getVictim(
        const ReplacementCandidates& candidates) const override;
    std::shared_ptr<ReplacementData> instantiateEntry() override;
};

} // namespace replacement_policy
} // namespace gem5

#endif // __MEM_CACHE_REPLACEMENT_POLICIES_TREASURE_LRU_RP_HH__
