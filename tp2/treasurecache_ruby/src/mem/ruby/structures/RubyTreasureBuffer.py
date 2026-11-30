from m5.params import *
from m5.SimObject import SimObject


class RubyTreasureBuffer(SimObject):
    type = "RubyTreasureBuffer"
    cxx_class = "gem5::ruby::TreasureBuffer"
    cxx_header = "mem/ruby/structures/TreasureBuffer.hh"

    enabled = Param.Bool(True, "Enable TreasureCache eviction-hidden buffer")
    num_entries = Param.Int(
        256, "Capacity of the fully-associative eviction-hidden buffer"
    )
    num_domains = Param.Int(
        2, "Number of CPU security domains tracked by the buffer"
    )
    global_threshold = Param.Int(
        128, "Maximum buffered blocks owned per security domain"
    )
    hit_latency = Param.Cycles(
        2, "Extra cycles to search CAM and read data from the buffer"
    )
    miss_latency = Param.Cycles(
        0, "Extra cycles on a buffer miss before issuing the memory fetch"
    )
    block_size = Param.Int(64, "Cache line size in bytes")
    seed = Param.UInt64(42, "PRNG seed for secure replacement")
