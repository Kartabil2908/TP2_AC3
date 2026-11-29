import unittest

from treasure_lru.model import CacheSimulator, Request


class CacheSimulatorTests(unittest.TestCase):
    def simulator(self, **kwargs):
        options = {
            "sets": 1,
            "ways": 1,
            "line_size": 64,
            "buffer_capacity": 2,
            "treasure_enabled": True,
        }
        options.update(kwargs)
        return CacheSimulator(**options)

    def test_lru_hit_updates_recency_and_replaces_oldest_line(self):
        simulator = self.simulator(ways=2, buffer_capacity=0)
        result = simulator.run([
            Request(0, 0),
            Request(64, 0),
            Request(0, 0),
            Request(128, 0),
            Request(0, 0),
            Request(64, 0),
        ])

        self.assertEqual(result.llc_hits, 2)
        self.assertEqual(result.memory_misses, 4)

    def test_cross_domain_eviction_can_be_served_from_treasure_buffer(self):
        simulator = self.simulator()
        result = simulator.run([
            Request(0, 0),
            Request(64, 1),
            Request(0, 0),
        ])

        self.assertEqual(result.cross_domain_evictions, 1)
        self.assertEqual(result.candidate_hits, 1)
        self.assertEqual(result.memory_misses, 2)
        self.assertEqual(result.buffer_occupancy, 1)

    def test_same_domain_eviction_is_not_buffered(self):
        result = self.simulator().run([
            Request(0, 0),
            Request(64, 0),
            Request(0, 0),
        ])

        self.assertEqual(result.cross_domain_evictions, 0)
        self.assertEqual(result.candidate_hits, 0)
        self.assertEqual(result.memory_misses, 3)

    def test_candidate_is_not_served_to_a_different_domain(self):
        result = self.simulator().run([
            Request(0, 0),
            Request(64, 1),
            Request(0, 1),
        ])

        self.assertEqual(result.candidate_hits, 0)
        self.assertEqual(result.memory_misses, 3)

    def test_fifo_lookup_does_not_refresh_entry(self):
        simulator = self.simulator()
        result = simulator.run([
            Request(0, 0),
            Request(64, 1),
            Request(0, 0),
            Request(128, 2),
            Request(192, 3),
            Request(0, 0),
        ])

        self.assertEqual(result.candidate_hits, 1)
        self.assertEqual(result.buffer_overwrites, 2)
        self.assertEqual(result.memory_misses, 5)

    def test_lru_baseline_has_no_treasure_candidate_hits(self):
        simulator = self.simulator(treasure_enabled=False)
        result = simulator.run([
            Request(0, 0),
            Request(64, 1),
            Request(0, 0),
        ])

        self.assertEqual(result.policy, "lru")
        self.assertEqual(result.candidate_hits, 0)
        self.assertEqual(result.memory_misses, 3)

    def test_invalid_configuration_is_rejected(self):
        with self.assertRaises(ValueError):
            CacheSimulator(sets=0)
        with self.assertRaises(ValueError):
            CacheSimulator(buffer_capacity=-1)


if __name__ == "__main__":
    unittest.main()
