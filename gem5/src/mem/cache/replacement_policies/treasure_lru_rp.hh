#ifndef __MEM_CACHE_REPLACEMENT_POLICIES_TREASURE_LRU_RP_HH__
#define __MEM_CACHE_REPLACEMENT_POLICIES_TREASURE_LRU_RP_HH__

#include "base/statistics.hh"
#include "mem/cache/replacement_policies/base.hh"
#include "mem/cache/replacement_policies/treasure_buffer.hh"

namespace gem5
{

struct TreasureLRURPParams;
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
        RequestorID owner = Request::invldRequestorId;
        bool hasLine = false;
        bool pendingEviction = false;
    };

    const unsigned blockSize;
    TreasureBuffer buffer;
    TreasureLRUStats policyStats;

    Addr alignAddress(Addr address) const;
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
