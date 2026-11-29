#include "treasure_lru/treasure_lru/treasure_buffer.h"

#include <cassert>
#include <cstdint>

int main()
{
  using treasure_poc::buffer;
  using treasure_poc::is_cross_domain_eviction;
  using treasure_poc::match;

  static_assert(!is_cross_domain_eviction(2, 2));
  static_assert(is_cross_domain_eviction(2, 3));

  buffer empty;
  assert(empty.size() == 0);
  assert(empty.lookup(0, 0) == match::absent);

  assert(!empty.insert(0, 0));
  assert(empty.lookup(0, 0) == match::same_domain);
  assert(empty.lookup(0, 1) == match::other_domain);
  assert(!empty.insert(0, 0));
  assert(empty.size() == 1);

  for (std::uint64_t block = 1; block < buffer::capacity; ++block)
    assert(!empty.insert(block, 1));
  assert(empty.size() == buffer::capacity);

  assert(empty.lookup(0, 0) == match::same_domain);
  assert(empty.insert(buffer::capacity, 1));
  assert(empty.lookup(0, 0) == match::absent);
  assert(empty.lookup(1, 1) == match::same_domain);
  assert(empty.size() == buffer::capacity);

  buffer fifo;
  for (std::uint64_t block = 0; block < buffer::capacity; ++block)
    fifo.insert(block, 0);
  assert(fifo.lookup(0, 0) == match::same_domain);
  fifo.insert(buffer::capacity, 0);
  assert(fifo.lookup(0, 0) == match::absent);

  fifo.erase(1);
  assert(fifo.lookup(1, 0) == match::absent);
  fifo.insert(42, 0);
  assert(fifo.lookup(42, 0) == match::same_domain);

  buffer shared_block;
  shared_block.insert(7, 1);
  shared_block.insert(7, 2);
  assert(shared_block.size() == 2);
  shared_block.erase(7);
  assert(shared_block.size() == 0);
  assert(shared_block.lookup(7, 1) == match::absent);
  assert(shared_block.lookup(7, 2) == match::absent);

  buffer independent;
  assert(independent.size() == 0);
}
