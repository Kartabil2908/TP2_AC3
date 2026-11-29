#include "gem5/src/mem/cache/replacement_policies/treasure_buffer.hh"

#include <cassert>
#include <cstdint>

int main()
{
    using gem5::replacement_policy::TreasureBuffer;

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
