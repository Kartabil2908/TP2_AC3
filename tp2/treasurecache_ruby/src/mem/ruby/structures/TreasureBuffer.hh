/*
 * TreasureCache eviction-hidden buffer for the Ruby MESI_Two_Level L2.
 *
 * Functional proof of concept for TP2 (AC3, PUC Minas). The buffer stores
 * the full data block of selected LLC evictions, the security_domain_list
 * (owners), per-domain counters and a global threshold, following the
 * placement and replacement policies of Li et al., "TreasureCache: Hiding
 * Cache Evictions Against Side-Channel Attacks", IEEE TDSC 21(5), 2024,
 * sections V-C, V-D and V-E.
 *
 * When `enabled` is false every query reports "absent", evictions are
 * ignored and no latency is added, so the protocol behaves as the
 * unmodified baseline.
 */

#ifndef __MEM_RUBY_STRUCTURES_TREASUREBUFFER_HH__
#define __MEM_RUBY_STRUCTURES_TREASUREBUFFER_HH__

#include <cstdint>
#include <random>
#include <vector>

#include "base/statistics.hh"
#include "base/types.hh"
#include "mem/packet.hh"
#include "mem/ruby/common/Address.hh"
#include "mem/ruby/common/DataBlock.hh"
#include "mem/ruby/common/MachineID.hh"
#include "mem/ruby/common/NetDest.hh"
#include "params/RubyTreasureBuffer.hh"
#include "sim/sim_object.hh"

namespace gem5
{

namespace ruby
{

class TreasureBuffer : public SimObject
{
  public:
    PARAMS(RubyTreasureBuffer);
    TreasureBuffer(const Params &p);

    // ---- Queries used by the L2 controller (SLICC) ----
    bool isEnabled() const { return enabled; }

    /** CAM lookup without side effects on statistics. */
    bool isPresent(Addr addr) const;

    /** CAM lookup on the demand path; counts lookups and tag matches. */
    bool probeDemand(Addr addr);

    /** Reads the stored block for a demand served by the buffer. */
    DataBlock readData(Addr addr);

    /** Counts one response message carrying buffer data. */
    void recordDataReturn(Addr addr);

    /** Counts one fetch forwarded to memory. */
    void recordMemoryAccess(Addr addr);

    /** kind: 0 = LLC hit, 1 = buffer hit, 2 = memory. */
    void recordLatency(int kind, Cycles latency);

    /** Latency of a response served from the buffer. */
    Cycles bufferHitLatency(Cycles base) const;

    /** Latency of a memory fetch after a buffer miss (CAM search). */
    Cycles memoryFetchLatency(Cycles base) const;

    /** Counts a CAM check performed when choosing an LLC victim. */
    bool checkReloadTrigger(Addr requested_addr);

    /**
     * Handles an LLC eviction whose final data is known.
     * exist_sharers: private caches that confirmed a copy (ACK_EXIST or
     * writeback data) during back-invalidation.
     */
    void handleEviction(Addr addr, const DataBlock &data, bool dirty,
                        const NetDest &exist_sharers,
                        const MachineID &evictor, bool has_evictor,
                        bool reload_triggered);

    /** Keeps the buffered copy coherent with functional writes. */
    int functionalWrite(Addr addr, Packet *pkt);

    /** Test/diagnostic helpers. */
    int occupancy() const;
    int ownerCount(int domain) const;

  private:
    struct Entry
    {
        bool valid = false;
        Addr addr = 0;
        DataBlock data;
        std::vector<bool> owners; // security_domain_list
    };

    int findIndex(Addr addr) const;
    bool hasOwners(const Entry &entry) const;
    void releaseOneOwnership(int domain, int exclude_index);
    void claimOwnership(int index, int domain);
    int selectSlot();

    const bool enabled;
    const int numEntries;
    const int numDomains;
    const int globalThreshold;
    const Cycles hitLatency;
    const Cycles missLatency;
    const int blockSize;

    std::vector<Entry> entries;
    std::vector<int> counters; // owned blocks per domain
    std::mt19937_64 rng;

    struct TreasureStats : public statistics::Group
    {
        TreasureStats(statistics::Group *parent);

        statistics::Scalar demandLookups;
        statistics::Scalar tagMatches;
        statistics::Scalar bufferDataHits;
        statistics::Scalar bufferDataReturns;
        statistics::Scalar memoryAccesses;
        statistics::Scalar reloadChecks;
        statistics::Scalar reloadTriggeredReplacements;

        statistics::Scalar evictionsObserved;
        statistics::Scalar evictionsWithSharers;
        statistics::Scalar evictionsFiltered;
        statistics::Scalar eligibleEvictions;
        statistics::Scalar insertions;
        statistics::Scalar reinsertions;
        statistics::Scalar dirtyEvictions;
        statistics::Scalar dirtyOverwrites;
        statistics::Scalar dirtyUpdatesOfNonEligible;
        statistics::Scalar ownershipInvalidations;
        statistics::Scalar secureEvictions;
        statistics::Scalar insertionsDropped;
        statistics::Scalar functionalWrites;
        statistics::Scalar peakOccupancy;

        statistics::Scalar llcHitCount;
        statistics::Scalar llcHitCycles;
        statistics::Scalar bufferHitCount;
        statistics::Scalar bufferHitCycles;
        statistics::Scalar memoryCount;
        statistics::Scalar memoryCycles;
        statistics::Histogram llcHitLatency;
        statistics::Histogram bufferHitLatency;
        statistics::Histogram memoryLatency;
    } stats;
};

} // namespace ruby
} // namespace gem5

#endif // __MEM_RUBY_STRUCTURES_TREASUREBUFFER_HH__
