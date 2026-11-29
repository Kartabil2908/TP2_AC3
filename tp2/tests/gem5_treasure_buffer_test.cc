#include "gem5/src/mem/cache/replacement_policies/treasure_buffer.hh"
#include "gem5/src/mem/cache/replacement_policies/treasure_domain.hh"

#include <cassert>
#include <cstdint>

int main()
{
    using gem5::replacement_policy::TreasureBuffer;
    using gem5::replacement_policy::treasureDomainForName;
    using gem5::replacement_policy::UnknownTreasureDomain;
    const std::vector<std::string> prefixes{"cpu0", "cpu1"};
    assert(treasureDomainForName("cpu0.icache", prefixes) == 0);
    assert(treasureDomainForName("cpu0.dcache", prefixes) == 0);
    assert(treasureDomainForName("cpu0.mmu.walker", prefixes) == 0);
    assert(treasureDomainForName("cpu1.data", prefixes) == 1);
    assert(treasureDomainForName("cpu10.data", prefixes) == UnknownTreasureDomain);
    assert(treasureDomainForName("l2", prefixes) == UnknownTreasureDomain);
    assert(treasureDomainForName("cpu0bad", prefixes) == UnknownTreasureDomain);
    const std::vector<std::string> aliases{"cpu0|switch_cpus0", "cpu1|switch_cpus1"};
    assert(treasureDomainForName("cpu0.data", aliases) == 0);
    assert(treasureDomainForName("switch_cpus0.data", aliases) == 0);
    assert(treasureDomainForName("cpu1.inst", aliases) == 1);
    assert(treasureDomainForName("switch_cpus1.inst", aliases) == 1);
    assert(treasureDomainForName("switch_cpus10.data", aliases) == UnknownTreasureDomain);
    assert(treasureDomainForName("cpu10.data", aliases) == UnknownTreasureDomain);
    assert(treasureDomainForName("switch_cpus1bad", aliases) == UnknownTreasureDomain);

    TreasureBuffer buffer;
    assert(buffer.size() == 0);
    assert(buffer.lookup(0, 0) == TreasureBuffer::Match::Absent);

    const auto first = buffer.insert(0, 7);
    assert(first.inserted && !first.overwritten);
    assert(buffer.lookup(0, 7) == TreasureBuffer::Match::SameDomain);
    assert(buffer.lookup(0, 8) == TreasureBuffer::Match::OtherDomain);
    assert(!buffer.insert(0, 7).inserted);

    for (std::uint64_t block = 1; block < TreasureBuffer::Capacity; ++block)
        assert(buffer.insert(block, 7).inserted);
    assert(buffer.size() == TreasureBuffer::Capacity);

    const auto overflow = buffer.insert(TreasureBuffer::Capacity, 7);
    assert(overflow.inserted && overflow.overwritten);
    assert(buffer.lookup(0, 7) == TreasureBuffer::Match::Absent);
    assert(buffer.lookup(1, 7) == TreasureBuffer::Match::SameDomain);

    buffer.insert(99, 1);
    buffer.insert(99, 2);
    buffer.erase(99);
    assert(buffer.lookup(99, 1) == TreasureBuffer::Match::Absent);
    assert(buffer.lookup(99, 2) == TreasureBuffer::Match::Absent);

    TreasureBuffer independent;
    assert(independent.size() == 0);
}
