#!/usr/bin/env python3
"""Generate the TreasureCache Ruby overlay from clean gem5 v24.1.0.3 sources."""
from pathlib import Path

SRC = Path.home() / "gem5-treasure-demo" / "src"
ROOT = Path.home() / "gem5-treasure-demo"
DST = Path("/mnt/d/TpAC3-trab2/TP2_AC3/tp2/treasurecache_ruby")


def patch_file(rel: str, replacements: list[tuple[str, str, str]]) -> None:
    text = (ROOT / rel).read_text()
    for label, old, new in replacements:
        assert old in text, f"Missing target in {rel}: {label}"
        assert text.count(old) == 1, f"Non-unique target in {rel}: {label}"
        text = text.replace(old, new, 1)
    out = DST / rel
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(text)
    print(f"Wrote {rel}")


def main() -> None:
    patch_file(
        "src/mem/slicc/symbols/StateMachine.py",
        [
            (
                "python_class_map",
                '    "RubyPrefetcher": "RubyPrefetcher",',
                '    "RubyPrefetcher": "RubyPrefetcher",\n'
                '    "TreasureBuffer": "RubyTreasureBuffer",',
            ),
        ],
    )

    patch_file(
        "src/mem/ruby/protocol/RubySlicc_Types.sm",
        [
            (
                "TreasureBuffer external type",
                'structure (RubyPrefetcher, external = "yes") {',
                """structure (TreasureBuffer, external = "yes") {
  bool isEnabled();
  bool isPresent(Addr);
  bool probeDemand(Addr);
  DataBlock readData(Addr);
  void recordDataReturn(Addr);
  void recordMemoryAccess(Addr);
  void recordLatency(int, Cycles);
  Cycles bufferHitLatency(Cycles);
  Cycles memoryFetchLatency(Cycles);
  bool checkReloadTrigger(Addr);
  void handleEviction(Addr, DataBlock, bool, NetDest, MachineID, bool, bool);
  int functionalWrite(Addr, Packet);
}

structure (RubyPrefetcher, external = "yes") {""",
            ),
        ],
    )

    patch_file(
        "src/mem/ruby/SConscript",
        [
            (
                "DebugFlag RubyTreasure",
                "DebugFlag('RubyPrefetcher')",
                "DebugFlag('RubyPrefetcher')\nDebugFlag('RubyTreasure')",
            ),
            (
                "CompoundFlag Ruby",
                "'RubyPrefetcher', 'RubyProtocol', 'RubyHitMiss'])",
                "'RubyPrefetcher', 'RubyProtocol', 'RubyHitMiss', 'RubyTreasure'])",
            ),
            (
                "MakeInclude TreasureBuffer.hh",
                "MakeInclude('structures/RubyPrefetcherProxy.hh')",
                "MakeInclude('structures/RubyPrefetcherProxy.hh')\n"
                "MakeInclude('structures/TreasureBuffer.hh')",
            ),
        ],
    )

    patch_file(
        "src/mem/ruby/structures/SConscript",
        [
            (
                "SimObject RubyTreasureBuffer",
                "SimObject('RubyPrefetcher.py', sim_objects=['RubyPrefetcher'])",
                "SimObject('RubyPrefetcher.py', sim_objects=['RubyPrefetcher'])\n"
                "SimObject('RubyTreasureBuffer.py', sim_objects=['RubyTreasureBuffer'])",
            ),
            (
                "Source TreasureBuffer.cc",
                "Source('RubyPrefetcherProxy.cc')",
                "Source('RubyPrefetcherProxy.cc')\nSource('TreasureBuffer.cc')",
            ),
        ],
    )

    patch_file(
        "src/mem/ruby/protocol/MESI_Two_Level-msg.sm",
        [
            (
                "ACK_EXIST/ACK_NOTEXIST",
                '  ACK, desc="Generic invalidate ack";',
                '  ACK, desc="Generic invalidate ack";\n'
                '  ACK_EXIST, desc="Invalidate ack when private cache held a copy";\n'
                '  ACK_NOTEXIST, desc="Invalidate ack when private cache had no copy";',
            ),
        ],
    )

    patch_file(
        "src/mem/ruby/protocol/MESI_Two_Level-dir.sm",
        [
            (
                "Directory I CleanReplacement/Data",
                "  transition(M, CleanReplacement, I) {",
                """  transition(I, CleanReplacement, I) {
    a_sendAck;
    k_popIncomingResponseQueue;
    kd_wakeUpDependents;
  }

  transition(I, Data, MI) {
    qw_queueMemoryWBRequest;
    k_popIncomingResponseQueue;
  }

  transition(M, CleanReplacement, I) {""",
            ),
        ],
    )

    patch_file(
        "src/mem/ruby/protocol/MESI_Two_Level-L1cache.sm",
        [
            (
                "L1 ack actions",
                """  action(fi_sendInvAck, "fi", desc="send data to the L2 cache") {
    peek(requestL1Network_in, RequestMsg) {
      enqueue(responseL1Network_out, ResponseMsg, l1_response_latency) {
        out_msg.addr := address;
        out_msg.Type := CoherenceResponseType:ACK;
        out_msg.Sender := machineID;
        out_msg.Destination.add(in_msg.Requestor);
        out_msg.MessageSize := MessageSizeType:Response_Control;
        out_msg.AckCount := 1;
      }
    }
  }""",
                """  action(fi_sendInvAck, "fi", desc="send data to the L2 cache") {
    peek(requestL1Network_in, RequestMsg) {
      enqueue(responseL1Network_out, ResponseMsg, l1_response_latency) {
        out_msg.addr := address;
        out_msg.Type := CoherenceResponseType:ACK;
        out_msg.Sender := machineID;
        out_msg.Destination.add(in_msg.Requestor);
        out_msg.MessageSize := MessageSizeType:Response_Control;
        out_msg.AckCount := 1;
      }
    }
  }

  action(fie_sendInvAckExist, "fie", desc="send ACK_EXIST to L2 or ACK to L1") {
    peek(requestL1Network_in, RequestMsg) {
      enqueue(responseL1Network_out, ResponseMsg, l1_response_latency) {
        out_msg.addr := address;
        if (machineIDToMachineType(in_msg.Requestor) == MachineType:L2Cache) {
          out_msg.Type := CoherenceResponseType:ACK_EXIST;
        } else {
          out_msg.Type := CoherenceResponseType:ACK;
        }
        out_msg.Sender := machineID;
        out_msg.Destination.add(in_msg.Requestor);
        out_msg.MessageSize := MessageSizeType:Response_Control;
        out_msg.AckCount := 1;
      }
    }
  }

  action(fin_sendInvAckNotExist, "fin", desc="send ACK_NOTEXIST to L2 or ACK to L1") {
    peek(requestL1Network_in, RequestMsg) {
      enqueue(responseL1Network_out, ResponseMsg, l1_response_latency) {
        out_msg.addr := address;
        if (machineIDToMachineType(in_msg.Requestor) == MachineType:L2Cache) {
          out_msg.Type := CoherenceResponseType:ACK_NOTEXIST;
        } else {
          out_msg.Type := CoherenceResponseType:ACK;
        }
        out_msg.Sender := machineID;
        out_msg.Destination.add(in_msg.Requestor);
        out_msg.MessageSize := MessageSizeType:Response_Control;
        out_msg.AckCount := 1;
      }
    }
  }""",
            ),
            (
                "NP/I Inv",
                """  transition({NP, I}, Inv) {
    fi_sendInvAck;
    l_popRequestQueue;
  }""",
                """  transition({NP, I}, Inv) {
    fin_sendInvAckNotExist;
    l_popRequestQueue;
  }""",
            ),
            (
                "S Inv",
                """  transition(S, Inv, I) {
    forward_eviction_to_cpu;
    fi_sendInvAck;
    l_popRequestQueue;
  }""",
                """  transition(S, Inv, I) {
    forward_eviction_to_cpu;
    fie_sendInvAckExist;
    l_popRequestQueue;
  }""",
            ),
            (
                "E Inv",
                """  transition(E, Inv, I) {
    // don't send data
    forward_eviction_to_cpu;
    fi_sendInvAck;
    l_popRequestQueue;
  }""",
                """  transition(E, Inv, I) {
    // don't send data
    forward_eviction_to_cpu;
    fie_sendInvAckExist;
    l_popRequestQueue;
  }""",
            ),
            (
                "IS/PF_IS Inv",
                """  transition({IS, IS_I}, Inv, IS_I) {
    fi_sendInvAck;
    l_popRequestQueue;
  }

  transition({PF_IS, PF_IS_I}, Inv, PF_IS_I) {
    fi_sendInvAck;
    l_popRequestQueue;
  }""",
                """  transition({IS, IS_I}, Inv, IS_I) {
    fin_sendInvAckNotExist;
    l_popRequestQueue;
  }

  transition({PF_IS, PF_IS_I}, Inv, PF_IS_I) {
    fin_sendInvAckNotExist;
    l_popRequestQueue;
  }""",
            ),
            (
                "IM/PF_IM/PF_SM Inv",
                """  transition(IM, Inv, IM) {
    fi_sendInvAck;
    l_popRequestQueue;
  }

  transition({PF_IM, PF_SM}, Inv, PF_IM) {
    fi_sendInvAck;
    l_popRequestQueue;
  }""",
                """  transition(IM, Inv, IM) {
    fin_sendInvAckNotExist;
    l_popRequestQueue;
  }

  transition(PF_IM, Inv, PF_IM) {
    fin_sendInvAckNotExist;
    l_popRequestQueue;
  }

  transition(PF_SM, Inv, PF_IM) {
    fie_sendInvAckExist;
    l_popRequestQueue;
  }""",
            ),
            (
                "SM Inv",
                """  transition(SM, Inv, IM) {
    forward_eviction_to_cpu;
    fi_sendInvAck;
    l_popRequestQueue;
  }""",
                """  transition(SM, Inv, IM) {
    forward_eviction_to_cpu;
    fie_sendInvAckExist;
    l_popRequestQueue;
  }""",
            ),
            (
                "SINK_WB_ACK Inv",
                """  transition(SINK_WB_ACK, Inv){
    fi_sendInvAck;
    l_popRequestQueue;
  }""",
                """  transition(SINK_WB_ACK, Inv){
    fin_sendInvAckNotExist;
    l_popRequestQueue;
  }""",
            ),
        ],
    )

    patch_file(
        "src/mem/ruby/protocol/MESI_Two_Level-L2cache.sm",
        [
            (
                "TreasureBuffer param",
                " : CacheMemory * L2cache;",
                " : CacheMemory * L2cache;\n   TreasureBuffer * treasure;",
            ),
            (
                "Buffer hit and ACK_EXIST/NOTEXIST events",
                """    L1_GET_INSTR,            desc="a L1I GET INSTR request for a block maped to us";
    L1_GETS,                 desc="a L1D GETS request for a block maped to us";
    L1_GETX,                 desc="a L1D GETX request for a block maped to us";""",
                """    L1_GET_INSTR,            desc="a L1I GET INSTR request for a block maped to us";
    L1_GETS,                 desc="a L1D GETS request for a block maped to us";
    L1_GETX,                 desc="a L1D GETX request for a block maped to us";
    L1_GET_INSTR_BufHit,     desc="a L1I GET INSTR served by TreasureBuffer";
    L1_GETS_BufHit,          desc="a L1D GETS served by TreasureBuffer";
    L1_GETX_BufHit,          desc="a L1D GETX served by TreasureBuffer";""",
            ),
            (
                "Ack_Exist/Ack_NotExist events",
                """    Ack,      desc="writeback ack";
    Ack_all,      desc="writeback ack";""",
                """    Ack,      desc="writeback ack";
    Ack_all,      desc="writeback ack";
    Ack_Exist, desc="invalidate ack with existing copy in L1";
    Ack_Exist_all, desc="final invalidate ack with existing copy in L1";
    Ack_NotExist, desc="invalidate ack without copy in L1";
    Ack_NotExist_all, desc="final invalidate ack without copy in L1";""",
            ),
            (
                "TBE fields",
                '    int pendingAcks,            desc="number of pending acks for invalidates during writeback";',
                '    int pendingAcks,            desc="number of pending acks for invalidates during writeback";\n'
                '    NetDest ExistSharers,       desc="L1s that confirmed a copy during back-invalidation";\n'
                '    MachineID Evictor,          desc="L1 that caused this replacement";\n'
                '    bool HasEvictor, default="false", desc="whether Evictor is valid";\n'
                '    bool ReloadTriggered, default="false", desc="whether replacement was caused by a buffer reload";\n'
                '    Tick FetchStartTick, default="0", desc="tick when memory fetch was issued";',
            ),
            (
                "functionalWrite",
                """    num_functional_writes := num_functional_writes +
        testAndWrite(addr, getCacheEntry(addr).DataBlk, pkt);
    return num_functional_writes;""",
                """    num_functional_writes := num_functional_writes +
        testAndWrite(addr, getCacheEntry(addr).DataBlk, pkt);
    num_functional_writes := num_functional_writes +
        treasure.functionalWrite(addr, pkt);
    return num_functional_writes;""",
            ),
            (
                "responseL2Network_in ACK_EXIST/NOTEXIST",
                """          } else if (in_msg.Type == CoherenceResponseType:ACK) {
            if ((getPendingAcks(tbe) - in_msg.AckCount) == 0) {
              trigger(Event:Ack_all, in_msg.addr, cache_entry, tbe);
            } else {
              trigger(Event:Ack, in_msg.addr, cache_entry, tbe);
            }""",
                """          } else if (in_msg.Type == CoherenceResponseType:ACK) {
            if ((getPendingAcks(tbe) - in_msg.AckCount) == 0) {
              trigger(Event:Ack_all, in_msg.addr, cache_entry, tbe);
            } else {
              trigger(Event:Ack, in_msg.addr, cache_entry, tbe);
            }
          } else if (in_msg.Type == CoherenceResponseType:ACK_EXIST) {
            if ((getPendingAcks(tbe) - in_msg.AckCount) == 0) {
              trigger(Event:Ack_Exist_all, in_msg.addr, cache_entry, tbe);
            } else {
              trigger(Event:Ack_Exist, in_msg.addr, cache_entry, tbe);
            }
          } else if (in_msg.Type == CoherenceResponseType:ACK_NOTEXIST) {
            if ((getPendingAcks(tbe) - in_msg.AckCount) == 0) {
              trigger(Event:Ack_NotExist_all, in_msg.addr, cache_entry, tbe);
            } else {
              trigger(Event:Ack_NotExist, in_msg.addr, cache_entry, tbe);
            }""",
            ),
            (
                "L1RequestL2Network_in probeDemand",
                """          if (L2cache.cacheAvail(in_msg.addr)) {
            // L2 does't have the line, but we have space for it in the L2
            trigger(L1Cache_request_type_to_event(in_msg.Type, in_msg.addr,
                                                  in_msg.Requestor, cache_entry),
                    in_msg.addr, cache_entry, tbe);""",
                """          if (L2cache.cacheAvail(in_msg.addr)) {
            // L2 does't have the line, but we have space for it in the L2
            if (!is_valid(tbe) &&
                (in_msg.Type == CoherenceRequestType:GETS ||
                 in_msg.Type == CoherenceRequestType:GET_INSTR ||
                 in_msg.Type == CoherenceRequestType:GETX) &&
                treasure.probeDemand(in_msg.addr)) {
              if (in_msg.Type == CoherenceRequestType:GETS) {
                trigger(Event:L1_GETS_BufHit, in_msg.addr, cache_entry, tbe);
              } else if (in_msg.Type == CoherenceRequestType:GET_INSTR) {
                trigger(Event:L1_GET_INSTR_BufHit, in_msg.addr, cache_entry, tbe);
              } else {
                trigger(Event:L1_GETX_BufHit, in_msg.addr, cache_entry, tbe);
              }
            } else {
              trigger(L1Cache_request_type_to_event(in_msg.Type, in_msg.addr,
                                                    in_msg.Requestor, cache_entry),
                      in_msg.addr, cache_entry, tbe);
            }""",
            ),
            (
                "a_issueFetchToMemory",
                """  action(a_issueFetchToMemory, "a", desc="fetch data from memory") {
    peek(L1RequestL2Network_in, RequestMsg) {
      enqueue(DirRequestL2Network_out, RequestMsg, l2_request_latency) {""",
                """  action(a_issueFetchToMemory, "a", desc="fetch data from memory") {
    treasure.recordMemoryAccess(address);
    assert(is_valid(tbe));
    tbe.FetchStartTick := clockEdge();
    peek(L1RequestL2Network_in, RequestMsg) {
      enqueue(DirRequestL2Network_out, RequestMsg,
              treasure.memoryFetchLatency(l2_request_latency)) {""",
            ),
            (
                "TreasureBuffer actions",
                "  // OTHER ACTIONS",
                """  // TREASURE BUFFER ACTIONS
  action(mb_writeDataFromBufferToCache, "mb", desc="Fill L2 cache from TreasureBuffer") {
    assert(is_valid(cache_entry));
    cache_entry.DataBlk := treasure.readData(address);
    cache_entry.Dirty := false;
  }

  action(db_sendDataFromBuffer, "db", desc="Send buffered block to requestor") {
    peek(L1RequestL2Network_in, RequestMsg) {
      enqueue(responseL2Network_out, ResponseMsg,
              treasure.bufferHitLatency(l2_response_latency)) {
        assert(is_valid(cache_entry));
        out_msg.addr := address;
        out_msg.Type := CoherenceResponseType:DATA;
        out_msg.Sender := machineID;
        out_msg.Destination.add(in_msg.Requestor);
        out_msg.DataBlk := cache_entry.DataBlk;
        out_msg.MessageSize := MessageSizeType:Response_Data;
        out_msg.AckCount := 0;
        treasure.recordDataReturn(address);
        treasure.recordLatency(1, treasure.bufferHitLatency(l2_response_latency));
      }
    }
  }

  action(dbx_sendExclusiveDataFromBuffer, "dbx", desc="Send buffered block exclusively to requestor") {
    peek(L1RequestL2Network_in, RequestMsg) {
      enqueue(responseL2Network_out, ResponseMsg,
              treasure.bufferHitLatency(l2_response_latency)) {
        assert(is_valid(cache_entry));
        out_msg.addr := address;
        out_msg.Type := CoherenceResponseType:DATA_EXCLUSIVE;
        out_msg.Sender := machineID;
        out_msg.Destination.add(in_msg.Requestor);
        out_msg.DataBlk := cache_entry.DataBlk;
        out_msg.MessageSize := MessageSizeType:Response_Data;
        out_msg.AckCount := 0;
        treasure.recordDataReturn(address);
        treasure.recordLatency(1, treasure.bufferHitLatency(l2_response_latency));
      }
    }
  }

  action(it_recordEvictionContext, "it", desc="Record evictor and reload status on TBE") {
    assert(is_valid(tbe));
    tbe.ExistSharers.clear();
    peek(L1RequestL2Network_in, RequestMsg) {
      tbe.Evictor := in_msg.Requestor;
      tbe.HasEvictor := true;
      tbe.ReloadTriggered := treasure.checkReloadTrigger(in_msg.addr);
    }
  }

  action(it_clearEvictionContext, "itc", desc="Clear eviction context for MEM_Inv") {
    assert(is_valid(tbe));
    tbe.ExistSharers.clear();
    tbe.HasEvictor := false;
    tbe.ReloadTriggered := false;
  }

  action(qa_addExistSharer, "qa", desc="Record L1 that confirmed holding a copy") {
    peek(responseL2Network_in, ResponseMsg) {
      assert(is_valid(tbe));
      tbe.ExistSharers.add(in_msg.Sender);
    }
  }

  action(tb_recordEvictionToBuffer, "tb", desc="Submit final evicted block to TreasureBuffer") {
    assert(is_valid(tbe));
    treasure.handleEviction(address, tbe.DataBlk, tbe.Dirty,
                            tbe.ExistSharers, tbe.Evictor,
                            tbe.HasEvictor, tbe.ReloadTriggered);
  }

  action(ul_profileLLCHitLatency, "ul", desc="Record LLC-hit response latency") {
    treasure.recordLatency(0, l2_response_latency);
  }

  action(um_profileMemLatency, "um", desc="Record memory response latency") {
    assert(is_valid(tbe));
    treasure.recordLatency(2, ticksToCycles(clockEdge() - tbe.FetchStartTick) + to_l1_latency);
  }

  // OTHER ACTIONS""",
            ),
            (
                "NP BufHit transitions",
                """  transition(NP, L1_GETX, IM) {
    qq_allocateL2CacheBlock;
    ll_clearSharers;
    // nn_addSharer;
    i_allocateTBE;
    xx_recordGetXL1ID;
    a_issueFetchToMemory;
    uu_profileMiss;
    jj_popL1RequestQueue;
  }""",
                """  transition(NP, L1_GETX, IM) {
    qq_allocateL2CacheBlock;
    ll_clearSharers;
    // nn_addSharer;
    i_allocateTBE;
    xx_recordGetXL1ID;
    a_issueFetchToMemory;
    uu_profileMiss;
    jj_popL1RequestQueue;
  }

  transition(NP, L1_GETS_BufHit, MT_MB) {
    qq_allocateL2CacheBlock;
    ll_clearSharers;
    nn_addSharer;
    mb_writeDataFromBufferToCache;
    dbx_sendExclusiveDataFromBuffer;
    uu_profileMiss;
    jj_popL1RequestQueue;
  }

  transition(NP, L1_GET_INSTR_BufHit, SS) {
    qq_allocateL2CacheBlock;
    ll_clearSharers;
    nn_addSharer;
    mb_writeDataFromBufferToCache;
    db_sendDataFromBuffer;
    uu_profileMiss;
    jj_popL1RequestQueue;
  }

  transition(NP, L1_GETX_BufHit, MT_MB) {
    qq_allocateL2CacheBlock;
    ll_clearSharers;
    mb_writeDataFromBufferToCache;
    db_sendDataFromBuffer;
    uu_profileMiss;
    jj_popL1RequestQueue;
  }""",
            ),
            (
                "Mem_Data latency recording",
                """  transition(ISS, Mem_Data, MT_MB) {
    m_writeDataToCache;
    ex_sendExclusiveDataToGetSRequestors;
    s_deallocateTBE;
    o_popIncomingResponseQueue;
  }

  transition(IS, Mem_Data, SS) {
    m_writeDataToCache;
    e_sendDataToGetSRequestors;
    s_deallocateTBE;
    o_popIncomingResponseQueue;
    kd_wakeUpDependents;
  }

  transition(IM, Mem_Data, MT_MB) {
    m_writeDataToCache;
    ee_sendDataToGetXRequestor;
    s_deallocateTBE;
    o_popIncomingResponseQueue;
  }""",
                """  transition(ISS, Mem_Data, MT_MB) {
    m_writeDataToCache;
    um_profileMemLatency;
    ex_sendExclusiveDataToGetSRequestors;
    s_deallocateTBE;
    o_popIncomingResponseQueue;
  }

  transition(IS, Mem_Data, SS) {
    m_writeDataToCache;
    um_profileMemLatency;
    e_sendDataToGetSRequestors;
    s_deallocateTBE;
    o_popIncomingResponseQueue;
    kd_wakeUpDependents;
  }

  transition(IM, Mem_Data, MT_MB) {
    m_writeDataToCache;
    um_profileMemLatency;
    ee_sendDataToGetXRequestor;
    s_deallocateTBE;
    o_popIncomingResponseQueue;
  }""",
            ),
            (
                "SS hits and replacements",
                """  // transitions from SS
  transition(SS, {L1_GETS, L1_GET_INSTR}) {
    ds_sendSharedDataToRequestor;
    nn_addSharer;
    set_setMRU;
    uu_profileHit;
    jj_popL1RequestQueue;
  }


  transition(SS, L1_GETX, SS_MB) {
    d_sendDataToRequestor;
    // fw_sendFwdInvToSharers;
    fwm_sendFwdInvToSharersMinusRequestor;
    set_setMRU;
    uu_profileHit;
    jj_popL1RequestQueue;
  }

  transition(SS, L1_UPGRADE, SS_MB) {
    fwm_sendFwdInvToSharersMinusRequestor;
    ts_sendInvAckToUpgrader;
    set_setMRU;
    uu_profileHit;
    jj_popL1RequestQueue;
  }

  transition(SS, L2_Replacement_clean, I_I) {
    i_allocateTBE;
    f_sendInvToSharers;
    rr_deallocateL2CacheBlock;
  }

  transition(SS, {L2_Replacement, MEM_Inv}, S_I) {
    i_allocateTBE;
    f_sendInvToSharers;
    rr_deallocateL2CacheBlock;
  }""",
                """  // transitions from SS
  transition(SS, {L1_GETS, L1_GET_INSTR}) {
    ds_sendSharedDataToRequestor;
    ul_profileLLCHitLatency;
    nn_addSharer;
    set_setMRU;
    uu_profileHit;
    jj_popL1RequestQueue;
  }


  transition(SS, L1_GETX, SS_MB) {
    d_sendDataToRequestor;
    ul_profileLLCHitLatency;
    // fw_sendFwdInvToSharers;
    fwm_sendFwdInvToSharersMinusRequestor;
    set_setMRU;
    uu_profileHit;
    jj_popL1RequestQueue;
  }

  transition(SS, L1_UPGRADE, SS_MB) {
    fwm_sendFwdInvToSharersMinusRequestor;
    ts_sendInvAckToUpgrader;
    set_setMRU;
    uu_profileHit;
    jj_popL1RequestQueue;
  }

  transition(SS, L2_Replacement_clean, I_I) {
    i_allocateTBE;
    it_recordEvictionContext;
    f_sendInvToSharers;
    rr_deallocateL2CacheBlock;
  }

  transition(SS, L2_Replacement, S_I) {
    i_allocateTBE;
    it_recordEvictionContext;
    f_sendInvToSharers;
    rr_deallocateL2CacheBlock;
  }

  transition(SS, MEM_Inv, S_I) {
    i_allocateTBE;
    it_clearEvictionContext;
    f_sendInvToSharers;
    rr_deallocateL2CacheBlock;
  }""",
            ),
            (
                "M hits and replacements",
                """  transition(M, L1_GETX, MT_MB) {
    d_sendDataToRequestor;
    set_setMRU;
    uu_profileHit;
    jj_popL1RequestQueue;
  }

  transition(M, L1_GET_INSTR, SS) {
    d_sendDataToRequestor;
    nn_addSharer;
    set_setMRU;
    uu_profileHit;
    jj_popL1RequestQueue;
  }

  transition(M, L1_GETS, MT_MB) {
    dd_sendExclusiveDataToRequestor;
    set_setMRU;
    uu_profileHit;
    jj_popL1RequestQueue;
  }

  transition(M, {L2_Replacement, MEM_Inv}, M_I) {
    i_allocateTBE;
    c_exclusiveReplacement;
    rr_deallocateL2CacheBlock;
  }

  transition(M, L2_Replacement_clean, M_I) {
    i_allocateTBE;
    c_exclusiveCleanReplacement;
    rr_deallocateL2CacheBlock;
  }""",
                """  transition(M, L1_GETX, MT_MB) {
    d_sendDataToRequestor;
    ul_profileLLCHitLatency;
    set_setMRU;
    uu_profileHit;
    jj_popL1RequestQueue;
  }

  transition(M, L1_GET_INSTR, SS) {
    d_sendDataToRequestor;
    ul_profileLLCHitLatency;
    nn_addSharer;
    set_setMRU;
    uu_profileHit;
    jj_popL1RequestQueue;
  }

  transition(M, L1_GETS, MT_MB) {
    dd_sendExclusiveDataToRequestor;
    ul_profileLLCHitLatency;
    set_setMRU;
    uu_profileHit;
    jj_popL1RequestQueue;
  }

  transition(M, L2_Replacement, M_I) {
    i_allocateTBE;
    it_recordEvictionContext;
    tb_recordEvictionToBuffer;
    c_exclusiveReplacement;
    rr_deallocateL2CacheBlock;
  }

  transition(M, MEM_Inv, M_I) {
    i_allocateTBE;
    it_clearEvictionContext;
    c_exclusiveReplacement;
    rr_deallocateL2CacheBlock;
  }

  transition(M, L2_Replacement_clean, M_I) {
    i_allocateTBE;
    it_recordEvictionContext;
    tb_recordEvictionToBuffer;
    c_exclusiveCleanReplacement;
    rr_deallocateL2CacheBlock;
  }""",
            ),
            (
                "MT replacements",
                """  transition(MT, {L2_Replacement, MEM_Inv}, MT_I) {
    i_allocateTBE;
    f_sendInvToSharers;
    rr_deallocateL2CacheBlock;
  }

  transition(MT, L2_Replacement_clean, MCT_I) {
    i_allocateTBE;
    f_sendInvToSharers;
    rr_deallocateL2CacheBlock;
  }""",
                """  transition(MT, L2_Replacement, MT_I) {
    i_allocateTBE;
    it_recordEvictionContext;
    f_sendInvToSharers;
    rr_deallocateL2CacheBlock;
  }

  transition(MT, MEM_Inv, MT_I) {
    i_allocateTBE;
    it_clearEvictionContext;
    f_sendInvToSharers;
    rr_deallocateL2CacheBlock;
  }

  transition(MT, L2_Replacement_clean, MCT_I) {
    i_allocateTBE;
    it_recordEvictionContext;
    f_sendInvToSharers;
    rr_deallocateL2CacheBlock;
  }""",
            ),
            (
                "writeback ack states",
                """  transition(I_I, Ack) {
    q_updateAck;
    o_popIncomingResponseQueue;
  }

  transition(I_I, Ack_all, M_I) {
    c_exclusiveCleanReplacement;
    o_popIncomingResponseQueue;
  }

  transition({MT_I, MCT_I}, WB_Data, M_I) {
    qq_writeDataToTBE;
    ct_exclusiveReplacementFromTBE;
    o_popIncomingResponseQueue;
  }

  transition(MCT_I, {WB_Data_clean, Ack_all}, M_I) {
    c_exclusiveCleanReplacement;
    o_popIncomingResponseQueue;
  }

  transition(MCT_I,  {L1_PUTX, L1_PUTX_old}){
    zz_stallAndWaitL1RequestQueue;
  }

  // L1 never changed Dirty data
  transition(MT_I, {WB_Data_clean, Ack_all}, M_I) {
    ct_exclusiveReplacementFromTBE;
    o_popIncomingResponseQueue;
  }

  transition(MT_I, {L1_PUTX, L1_PUTX_old}){
    zz_stallAndWaitL1RequestQueue;
  }

  // possible race between unblock and immediate replacement
  transition({MT_MB,SS_MB}, {L1_PUTX, L1_PUTX_old}) {
    zz_stallAndWaitL1RequestQueue;
  }

  transition(S_I, Ack) {
    q_updateAck;
    o_popIncomingResponseQueue;
  }

  transition(S_I, Ack_all, M_I) {
    ct_exclusiveReplacementFromTBE;
    o_popIncomingResponseQueue;
  }""",
                """  transition(I_I, {Ack, Ack_NotExist}) {
    q_updateAck;
    o_popIncomingResponseQueue;
  }

  transition(I_I, Ack_Exist) {
    qa_addExistSharer;
    q_updateAck;
    o_popIncomingResponseQueue;
  }

  transition(I_I, {Ack_all, Ack_NotExist_all}, M_I) {
    tb_recordEvictionToBuffer;
    c_exclusiveCleanReplacement;
    o_popIncomingResponseQueue;
  }

  transition(I_I, Ack_Exist_all, M_I) {
    qa_addExistSharer;
    tb_recordEvictionToBuffer;
    c_exclusiveCleanReplacement;
    o_popIncomingResponseQueue;
  }

  transition({MT_I, MCT_I}, WB_Data, M_I) {
    qa_addExistSharer;
    qq_writeDataToTBE;
    tb_recordEvictionToBuffer;
    ct_exclusiveReplacementFromTBE;
    o_popIncomingResponseQueue;
  }

  transition(MCT_I, WB_Data_clean, M_I) {
    qa_addExistSharer;
    qq_writeDataToTBE;
    tb_recordEvictionToBuffer;
    c_exclusiveCleanReplacement;
    o_popIncomingResponseQueue;
  }

  transition(MCT_I, Ack_Exist_all, M_I) {
    qa_addExistSharer;
    tb_recordEvictionToBuffer;
    c_exclusiveCleanReplacement;
    o_popIncomingResponseQueue;
  }

  transition(MCT_I, {Ack_all, Ack_NotExist_all}, M_I) {
    tb_recordEvictionToBuffer;
    c_exclusiveCleanReplacement;
    o_popIncomingResponseQueue;
  }

  transition(MCT_I,  {L1_PUTX, L1_PUTX_old}){
    zz_stallAndWaitL1RequestQueue;
  }

  // L1 never changed Dirty data
  transition(MT_I, WB_Data_clean, M_I) {
    qa_addExistSharer;
    qq_writeDataToTBE;
    tb_recordEvictionToBuffer;
    ct_exclusiveReplacementFromTBE;
    o_popIncomingResponseQueue;
  }

  transition(MT_I, Ack_Exist_all, M_I) {
    qa_addExistSharer;
    tb_recordEvictionToBuffer;
    ct_exclusiveReplacementFromTBE;
    o_popIncomingResponseQueue;
  }

  transition(MT_I, {Ack_all, Ack_NotExist_all}, M_I) {
    tb_recordEvictionToBuffer;
    ct_exclusiveReplacementFromTBE;
    o_popIncomingResponseQueue;
  }

  transition(MT_I, {L1_PUTX, L1_PUTX_old}){
    zz_stallAndWaitL1RequestQueue;
  }

  // possible race between unblock and immediate replacement
  transition({MT_MB,SS_MB}, {L1_PUTX, L1_PUTX_old}) {
    zz_stallAndWaitL1RequestQueue;
  }

  transition(S_I, {Ack, Ack_NotExist}) {
    q_updateAck;
    o_popIncomingResponseQueue;
  }

  transition(S_I, Ack_Exist) {
    qa_addExistSharer;
    q_updateAck;
    o_popIncomingResponseQueue;
  }

  transition(S_I, {Ack_all, Ack_NotExist_all}, M_I) {
    tb_recordEvictionToBuffer;
    ct_exclusiveReplacementFromTBE;
    o_popIncomingResponseQueue;
  }

  transition(S_I, Ack_Exist_all, M_I) {
    qa_addExistSharer;
    tb_recordEvictionToBuffer;
    ct_exclusiveReplacementFromTBE;
    o_popIncomingResponseQueue;
  }""",
            ),
        ],
    )

    patch_file(
        "configs/ruby/MESI_Two_Level.py",
        [
            (
                "default RubyTreasureBuffer",
                """        l2_cntrl = L2Cache_Controller(
            version=i,
            L2cache=l2_cache,
            transitions_per_cycle=options.ports,
            ruby_system=ruby_system,
        )""",
                """        l2_kwargs = {}
        if hasattr(L2Cache_Controller, "treasure"):
            l2_kwargs["treasure"] = RubyTreasureBuffer(enabled=False)
        l2_cntrl = L2Cache_Controller(
            version=i,
            L2cache=l2_cache,
            transitions_per_cycle=options.ports,
            ruby_system=ruby_system,
            **l2_kwargs,
        )""",
            ),
        ],
    )


if __name__ == "__main__":
    main()
