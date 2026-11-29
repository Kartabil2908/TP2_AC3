#include "mem/cache/replacement_policies/treasure_lru_rp.hh"

#include <algorithm>
#include <cassert>
#include <memory>

#include "base/logging.hh"
#include "mem/packet.hh"
#include "params/TreasureLRURP.hh"
#include "sim/cur_tick.hh"

namespace gem5
{

TreasureLRUStats::TreasureLRUStats(replacement_policy::TreasureLRU *parent)
    : statistics::Group(parent),
      ADD_STAT(crossDomainEvictions, statistics::units::Count::get(),
               "Valid LLC evictions caused by a different requestor"),
      ADD_STAT(sameDomainEvictions, statistics::units::Count::get(),
               "Valid LLC evictions caused by the same requestor"),
      ADD_STAT(bufferInsertions, statistics::units::Count::get(),
               "Cross-domain victims inserted into the shadow buffer"),
      ADD_STAT(bufferOverwrites, statistics::units::Count::get(),
               "FIFO insertions that replace a valid buffer entry"),
      ADD_STAT(demandMissChecks, statistics::units::Count::get(),
               "Demand misses checked against the shadow buffer"),
      ADD_STAT(candidateHits, statistics::units::Count::get(),
               "Same-domain shadow-buffer tag matches; not served as hits"),
      ADD_STAT(otherDomainMatches, statistics::units::Count::get(),
               "Shadow-buffer tags owned by a different requestor")
{
}

namespace replacement_policy
{

TreasureLRU::TreasureLRU(const Params& params)
    : Base(params), blockSize(params.block_size), policyStats(this)
{
    fatal_if(blockSize == 0 || (blockSize & (blockSize - 1)) != 0,
             "TreasureLRU block_size must be a non-zero power of two");
}

Addr
TreasureLRU::alignAddress(Addr address) const
{
    return address & ~(static_cast<Addr>(blockSize) - 1);
}

void
TreasureLRU::eraseBufferedBlock(Addr address)
{
    buffer.erase(alignAddress(address));
}

void
TreasureLRU::invalidate(
    const std::shared_ptr<ReplacementData>& replacement_data)
{
    auto data = std::static_pointer_cast<TreasureReplData>(replacement_data);
    data->lastTouchTick = 0;

    if (!data->pendingEviction) {
        data->hasLine = false;
        data->blockAddress = 0;
        data->owner = Request::invldRequestorId;
    }
}

void
TreasureLRU::touch(
    const std::shared_ptr<ReplacementData>& replacement_data) const
{
    std::static_pointer_cast<TreasureReplData>(
        replacement_data)->lastTouchTick = curTick();
}

void
TreasureLRU::touch(
    const std::shared_ptr<ReplacementData>& replacement_data,
    const PacketPtr)
{
    touch(replacement_data);
}

void
TreasureLRU::reset(
    const std::shared_ptr<ReplacementData>& replacement_data) const
{
    auto data = std::static_pointer_cast<TreasureReplData>(replacement_data);
    data->lastTouchTick = curTick();
    data->hasLine = false;
    data->pendingEviction = false;
}

void
TreasureLRU::reset(
    const std::shared_ptr<ReplacementData>& replacement_data,
    const PacketPtr pkt)
{
    auto data = std::static_pointer_cast<TreasureReplData>(replacement_data);

    if (data->pendingEviction && data->hasLine) {
        const auto requester = pkt->req->requestorId();
        if (data->owner != requester) {
            ++policyStats.crossDomainEvictions;
            const auto result = buffer.insert(data->blockAddress, data->owner);
            policyStats.bufferInsertions += result.inserted;
            policyStats.bufferOverwrites += result.overwritten;
        } else {
            ++policyStats.sameDomainEvictions;
        }
    }

    const Addr new_address = alignAddress(pkt->getAddr());
    eraseBufferedBlock(new_address);
    data->blockAddress = new_address;
    data->owner = pkt->req->requestorId();
    data->hasLine = true;
    data->pendingEviction = false;
    data->lastTouchTick = curTick();
}

void
TreasureLRU::notifyMiss(const PacketPtr pkt)
{
    if (!pkt->isDemand())
        return;

    ++policyStats.demandMissChecks;
    const auto requester = pkt->req->requestorId();
    switch (buffer.lookup(alignAddress(pkt->getAddr()), requester)) {
      case TreasureBuffer::Match::SameDomain:
        ++policyStats.candidateHits;
        break;
      case TreasureBuffer::Match::OtherDomain:
        ++policyStats.otherDomainMatches;
        break;
      case TreasureBuffer::Match::Absent:
        break;
    }
}

ReplaceableEntry*
TreasureLRU::getVictim(const ReplacementCandidates& candidates) const
{
    assert(!candidates.empty());
    auto victim = candidates.front();
    for (auto* candidate : candidates) {
        const auto candidate_data =
            std::static_pointer_cast<TreasureReplData>(
                candidate->replacementData);
        const auto victim_data =
            std::static_pointer_cast<TreasureReplData>(
                victim->replacementData);
        if (candidate_data->lastTouchTick < victim_data->lastTouchTick)
            victim = candidate;
    }

    auto victim_data = std::static_pointer_cast<TreasureReplData>(
        victim->replacementData);
    victim_data->pendingEviction = victim_data->hasLine;
    return victim;
}

std::shared_ptr<ReplacementData>
TreasureLRU::instantiateEntry()
{
    return std::make_shared<TreasureReplData>();
}

} // namespace replacement_policy
} // namespace gem5
