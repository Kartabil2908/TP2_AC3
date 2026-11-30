/*
 * TreasureCache eviction-hidden buffer for the Ruby MESI_Two_Level L2.
 * See TreasureBuffer.hh for the scope and the reference design.
 */

#include "mem/ruby/structures/TreasureBuffer.hh"

#include <algorithm>

#include "base/intmath.hh"
#include "base/logging.hh"
#include "debug/RubyTreasure.hh"
#include "mem/ruby/protocol/MachineType.hh"

namespace gem5
{

namespace ruby
{

TreasureBuffer::TreasureBuffer(const Params &p)
    : SimObject(p), enabled(p.enabled), numEntries(p.num_entries),
      numDomains(p.num_domains), globalThreshold(p.global_threshold),
      hitLatency(p.hit_latency), missLatency(p.miss_latency),
      blockSize(p.block_size), entries(p.num_entries),
      counters(p.num_domains, 0), rng(p.seed), stats(this)
{
    fatal_if(numEntries <= 0, "TreasureBuffer needs at least one entry");
    fatal_if(numDomains <= 0, "TreasureBuffer needs at least one domain");
    fatal_if(globalThreshold <= 0, "global_threshold must be positive");
    fatal_if(!isPowerOf2(blockSize), "block_size must be a power of two");
    warn_if(enabled && numEntries < globalThreshold * numDomains,
            "TreasureBuffer: num_entries (%d) < global_threshold (%d) x "
            "domains (%d); an unowned victim is not guaranteed and "
            "insertions may be dropped.", numEntries, globalThreshold,
            numDomains);
    for (auto &entry : entries)
        entry.owners.assign(numDomains, false);
}

int
TreasureBuffer::findIndex(Addr addr) const
{
    const Addr line = makeLineAddress(addr, floorLog2(blockSize));
    for (int i = 0; i < numEntries; ++i) {
        if (entries[i].valid && entries[i].addr == line)
            return i;
    }
    return -1;
}

bool
TreasureBuffer::isPresent(Addr addr) const
{
    return enabled && findIndex(addr) >= 0;
}

bool
TreasureBuffer::probeDemand(Addr addr)
{
    if (!enabled)
        return false;
    ++stats.demandLookups;
    const bool match = findIndex(addr) >= 0;
    if (match)
        ++stats.tagMatches;
    return match;
}

DataBlock
TreasureBuffer::readData(Addr addr)
{
    const int index = findIndex(addr);
    panic_if(!enabled || index < 0,
             "TreasureBuffer: data read for absent block %#x", addr);
    ++stats.bufferDataHits;
    DPRINTF(RubyTreasure, "buffer data hit %#x slot %d\n", addr, index);
    return entries[index].data;
}

void
TreasureBuffer::recordDataReturn(Addr addr)
{
    ++stats.bufferDataReturns;
    DPRINTF(RubyTreasure, "buffer data returned for %#x\n", addr);
}

void
TreasureBuffer::recordMemoryAccess(Addr addr)
{
    ++stats.memoryAccesses;
}

void
TreasureBuffer::recordLatency(int kind, Cycles latency)
{
    const auto cycles = static_cast<double>(latency);
    switch (kind) {
      case 0:
        ++stats.llcHitCount;
        stats.llcHitCycles += cycles;
        stats.llcHitLatency.sample(cycles);
        break;
      case 1:
        ++stats.bufferHitCount;
        stats.bufferHitCycles += cycles;
        stats.bufferHitLatency.sample(cycles);
        break;
      default:
        ++stats.memoryCount;
        stats.memoryCycles += cycles;
        stats.memoryLatency.sample(cycles);
        break;
    }
}

Cycles
TreasureBuffer::bufferHitLatency(Cycles base) const
{
    return Cycles(base + hitLatency);
}

Cycles
TreasureBuffer::memoryFetchLatency(Cycles base) const
{
    return enabled ? Cycles(base + missLatency) : base;
}

bool
TreasureBuffer::checkReloadTrigger(Addr requested_addr)
{
    if (!enabled)
        return false;
    ++stats.reloadChecks;
    return findIndex(requested_addr) >= 0;
}

bool
TreasureBuffer::hasOwners(const Entry &entry) const
{
    return std::any_of(entry.owners.begin(), entry.owners.end(),
                       [](bool owner) { return owner; });
}

void
TreasureBuffer::releaseOneOwnership(int domain, int exclude_index)
{
    std::vector<int> owned;
    for (int i = 0; i < numEntries; ++i) {
        if (i != exclude_index && entries[i].valid && entries[i].owners[domain])
            owned.push_back(i);
    }
    panic_if(owned.empty(), "TreasureBuffer counter out of sync");
    std::uniform_int_distribution<std::size_t> pick(0, owned.size() - 1);
    const int released = owned[pick(rng)];
    entries[released].owners[domain] = false;
    --counters[domain];
    ++stats.ownershipInvalidations;
    DPRINTF(RubyTreasure, "domain %d released slot %d (%#x)\n", domain,
            released, entries[released].addr);
}

void
TreasureBuffer::claimOwnership(int index, int domain)
{
    Entry &entry = entries[index];
    if (entry.owners[domain])
        return;
    if (counters[domain] >= globalThreshold)
        releaseOneOwnership(domain, index);
    entry.owners[domain] = true;
    ++counters[domain];
}

int
TreasureBuffer::selectSlot()
{
    for (int i = 0; i < numEntries; ++i) {
        if (!entries[i].valid)
            return i;
    }
    // secure_eviction: only blocks with no owner can be replaced.
    std::vector<int> unowned;
    for (int i = 0; i < numEntries; ++i) {
        if (!hasOwners(entries[i]))
            unowned.push_back(i);
    }
    if (unowned.empty())
        return -1;
    std::uniform_int_distribution<std::size_t> pick(0, unowned.size() - 1);
    const int slot = unowned[pick(rng)];
    ++stats.secureEvictions;
    DPRINTF(RubyTreasure, "secure eviction of slot %d (%#x)\n", slot,
            entries[slot].addr);
    return slot;
}

void
TreasureBuffer::handleEviction(Addr addr, const DataBlock &data, bool dirty,
                               const NetDest &exist_sharers,
                               const MachineID &evictor, bool has_evictor,
                               bool reload_triggered)
{
    if (!enabled)
        return;

    ++stats.evictionsObserved;
    if (dirty)
        ++stats.dirtyEvictions;

    std::vector<bool> owners(numDomains, false);
    bool any_sharer = false;
    for (int d = 0; d < numDomains; ++d) {
        MachineID l1 = {MachineType_L1Cache, static_cast<NodeID>(d)};
        if (exist_sharers.isElement(l1)) {
            owners[d] = true;
            any_sharer = true;
        }
    }
    if (any_sharer)
        ++stats.evictionsWithSharers;
    if (reload_triggered)
        ++stats.reloadTriggeredReplacements;

    int index = findIndex(addr);
    const bool eligible = any_sharer || reload_triggered;

    if (!eligible) {
        ++stats.evictionsFiltered;
        if (index >= 0) {
            // Never leave a stale copy: refresh the buffered data.
            entries[index].data = data;
            if (dirty)
                ++stats.dirtyUpdatesOfNonEligible;
        }
        return;
    }

    ++stats.eligibleEvictions;
    if (has_evictor && evictor.getType() == MachineType_L1Cache &&
        static_cast<int>(evictor.getNum()) < numDomains) {
        owners[evictor.getNum()] = true;
    }

    if (index >= 0) {
        ++stats.reinsertions;
        entries[index].data = data;
        if (dirty)
            ++stats.dirtyOverwrites;
    } else {
        // Release ownership first so that an unowned slot exists.
        for (int d = 0; d < numDomains; ++d) {
            if (owners[d] && counters[d] >= globalThreshold)
                releaseOneOwnership(d, -1);
        }
        index = selectSlot();
        if (index < 0) {
            ++stats.insertionsDropped;
            warn_once("TreasureBuffer: insertion dropped (no unowned slot)");
            return;
        }
        Entry &entry = entries[index];
        for (int d = 0; d < numDomains; ++d) {
            if (entry.valid && entry.owners[d])
                --counters[d];
        }
        entry.valid = true;
        entry.addr = makeLineAddress(addr, floorLog2(blockSize));
        entry.data = data;
        entry.owners.assign(numDomains, false);
        ++stats.insertions;
    }

    for (int d = 0; d < numDomains; ++d) {
        if (owners[d])
            claimOwnership(index, d);
    }
    stats.peakOccupancy = std::max(stats.peakOccupancy.value(),
                                   static_cast<double>(occupancy()));
    DPRINTF(RubyTreasure, "buffered %#x slot %d dirty %d reload %d\n", addr,
            index, dirty, reload_triggered);
}

int
TreasureBuffer::functionalWrite(Addr addr, Packet *pkt)
{
    if (!enabled)
        return 0;
    const int index = findIndex(pkt->getAddr());
    if (index < 0)
        return 0;
    const Addr line = entries[index].addr;
    const uint8_t *bytes = pkt->getConstPtr<uint8_t>();
    const unsigned start = pkt->getAddr() - line;
    for (unsigned i = 0; i < pkt->getSize(); ++i)
        entries[index].data.setByte(start + i, bytes[i]);
    ++stats.functionalWrites;
    return 1;
}

int
TreasureBuffer::occupancy() const
{
    return static_cast<int>(std::count_if(entries.begin(), entries.end(),
        [](const Entry &entry) { return entry.valid; }));
}

int
TreasureBuffer::ownerCount(int domain) const
{
    return counters.at(domain);
}

TreasureBuffer::TreasureStats::TreasureStats(statistics::Group *parent)
    : statistics::Group(parent),
      ADD_STAT(demandLookups, statistics::units::Count::get(),
               "Demand LLC misses looked up in the buffer CAM"),
      ADD_STAT(tagMatches, statistics::units::Count::get(),
               "tag_match: demand CAM lookups that found the block"),
      ADD_STAT(bufferDataHits, statistics::units::Count::get(),
               "buffer_data_hit: demands whose data was read from the "
               "buffer and filled into the LLC"),
      ADD_STAT(bufferDataReturns, statistics::units::Count::get(),
               "buffer_data_return: responses carrying buffer data sent "
               "to the requesting L1"),
      ADD_STAT(memoryAccesses, statistics::units::Count::get(),
               "memory_access: demand fetches forwarded to memory"),
      ADD_STAT(reloadChecks, statistics::units::Count::get(),
               "CAM checks while selecting an LLC victim"),
      ADD_STAT(reloadTriggeredReplacements, statistics::units::Count::get(),
               "LLC evictions caused by a reload from the buffer"),
      ADD_STAT(evictionsObserved, statistics::units::Count::get(),
               "LLC evictions seen by the buffer"),
      ADD_STAT(evictionsWithSharers, statistics::units::Count::get(),
               "Evictions with confirmed private copies (ACK_EXIST)"),
      ADD_STAT(evictionsFiltered, statistics::units::Count::get(),
               "Evictions rejected by the secure placement policy"),
      ADD_STAT(eligibleEvictions, statistics::units::Count::get(),
               "Evictions accepted by the secure placement policy"),
      ADD_STAT(insertions, statistics::units::Count::get(),
               "New blocks written to the buffer"),
      ADD_STAT(reinsertions, statistics::units::Count::get(),
               "Eligible evictions of blocks already buffered"),
      ADD_STAT(dirtyEvictions, statistics::units::Count::get(),
               "Dirty LLC evictions observed"),
      ADD_STAT(dirtyOverwrites, statistics::units::Count::get(),
               "Buffered copies overwritten by newer dirty data"),
      ADD_STAT(dirtyUpdatesOfNonEligible, statistics::units::Count::get(),
               "Dirty refreshes of buffered copies on filtered evictions"),
      ADD_STAT(ownershipInvalidations, statistics::units::Count::get(),
               "ownership_invalidation events (counter overflow)"),
      ADD_STAT(secureEvictions, statistics::units::Count::get(),
               "secure_eviction events (unowned block replaced)"),
      ADD_STAT(insertionsDropped, statistics::units::Count::get(),
               "Eligible evictions dropped for lack of an unowned slot"),
      ADD_STAT(functionalWrites, statistics::units::Count::get(),
               "Functional writes applied to buffered copies"),
      ADD_STAT(peakOccupancy, statistics::units::Count::get(),
               "Peak number of valid entries"),
      ADD_STAT(llcHitCount, statistics::units::Count::get(),
               "LLC-hit responses with recorded latency"),
      ADD_STAT(llcHitCycles, statistics::units::Cycle::get(),
               "Sum of modeled LLC-hit response latencies"),
      ADD_STAT(bufferHitCount, statistics::units::Count::get(),
               "Buffer-hit responses with recorded latency"),
      ADD_STAT(bufferHitCycles, statistics::units::Cycle::get(),
               "Sum of modeled buffer-hit response latencies"),
      ADD_STAT(memoryCount, statistics::units::Count::get(),
               "Memory responses with recorded latency"),
      ADD_STAT(memoryCycles, statistics::units::Cycle::get(),
               "Sum of measured memory response latencies"),
      ADD_STAT(llcHitLatency, statistics::units::Cycle::get(),
               "LLC-hit response latency at the L2 controller"),
      ADD_STAT(bufferHitLatency, statistics::units::Cycle::get(),
               "Buffer-hit response latency at the L2 controller"),
      ADD_STAT(memoryLatency, statistics::units::Cycle::get(),
               "Memory response latency at the L2 controller")
{
    llcHitLatency.init(10);
    bufferHitLatency.init(10);
    memoryLatency.init(10);
}

} // namespace ruby
} // namespace gem5
