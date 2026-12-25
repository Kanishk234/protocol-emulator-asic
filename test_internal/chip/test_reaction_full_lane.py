"""The 7-clock reaction in a busy lane (ARCHITECTURE.md §5.5), through the chip's pins only.

scripts/formal_pin_reaction.py proves the 7 clocks for a rule that is loaded alone. Here the same rule has company:
all 12 rules of its lane are in use, one of the others is ready on every clock, a routine runs, and the host sends
and reads tokens without a pause. The other tests show what the 7 clocks need: `urgent`, no ready rule above it, and
a free output.

Clocks are counted as in the write-up, section 3.9: the input changes in clock 0, and the result is the clock in
which the output has its new level.
"""

import random
from collections import Counter

import cocotb
from cocotb.triggers import ClockCycles, FallingEdge, RisingEdge, Timer

from chiplib import HM, TAGS, load_sequence, start
from host.host import lane_addr
from tripc.compiler import compile_text

PASSES = 32                                   # SRAM address of the first table, after the 32 entry words


def firmware(lanes=1, full=True, urgent=True, above=0, more=""):
    """Lane k copies the level of ui[k] to uo[k] with one rule. `full` fills the other slots of its lane. `above`
    puts that many urgent rules before it, and all of them are ready in the clock in which the change arrives."""
    text = f"program reaction\n{more}\ntable PASSES:\n    0, 0\n"
    if full:
        path = ["HOST_IN"] + [f"L{k}.O1" for k in reversed(range(lanes))]       # the host's tokens visit every lane
        for reader, sender in zip([f"L{k}.I1" for k in reversed(range(lanes))] + ["HOST_OUT"], path):
            text += f"connect {reader} <- {sender} accept=DATA\n"
    for k in range(lanes):
        rules = [f"slot urgent: when f{i} == 0, I0 is EVENT do AND none <- I0, 0 -> f{i}" for i in range(above)]
        rules.append(f"slot{' urgent' * urgent}: when I0 is EVENT do SHR O0 <- I0, 15, deq")
        if full:
            rules.append("slot: when I1 is DATA do ADD O1 <- I1, 1, deq")       # passes the host's token on
            rules.append(f"slot: when rb == 0 do CALL work{k}")                 # starts the routine again at once
            rules += [f"slot: when f{i} == 1 do MOVB none <- zero, 1 -> f{i}" for i in range(above)]
            states = 11 - len(rules)                                            # a ring: a rule is always ready
            ring = ["ADD r1 <- r1, 1", "MOV O1 <- r1, tag EVENT"] + ["XOR none <- r1, r2"] * (states - 2)
            rules += [f"slot: when S{i} do {do} then S{(i + 1) % states}" for i, do in enumerate(ring)]
            rules.append(f"slot: when S1 do ADD r2 <- r2, 1 then S{2 % states}")    # when O1 is still full
            assert len(rules) == 12
        text += f"""
pin U{2 * k}: pin_a=ui{k} ev_edge=both
pin U{2 * k + 1}: pin_a=uo{k} txmode=level idle=0
own uo{k} U{2 * k + 1}
connect L{k}.I0 <- U{2 * k}.rx
connect U{2 * k + 1}.tx <- L{k}.O0
lane L{k}:
    states S0 S1 S2 S3 S4 S5 S6 S7
    """ + "\n    ".join(rules) + "\n"
        if full:
            text += f"""table WORDS{k}:
    {', '.join(['0'] * 16)}
routine work{k}:                              # adds one to 15 words of memory, then counts the pass
    ldi r3, 15
  next{k}:
    ld r0, r3, WORDS{k}
    add r0, r0, 1
    st r0, r3, WORDS{k}
    djnz r3, next{k}
    ldi r3, PASSES
    ld r0, r3, {k}
    add r0, r0, 1
    st r0, r3, {k}
    ret
"""
    return text


async def begin(dut, text):
    p = await start(dut)
    for address, words in load_sequence(compile_text(text)[0]):
        await p.write(address, words)
    return p


async def progress(p, lanes):
    """For each lane: turns of the ring (r1), turns that found O1 full (r2), and passes of the routine. The host reads
    them while the lanes run."""
    return [(await p.read(lane_addr(k, "r1"), 2)) + (await p.read(HM["sram"] + PASSES + k)) for k in range(lanes)]


async def react(dut, p, lanes=1, edges=400, gaps=(4, 100), talk=True):
    """Change each input `edges` times at random moments while the host talks to the chip. Returns the clocks of every
    reaction, lane by lane, and the number of tokens that made the round trip meanwhile."""
    now, busy, sent = 0, True, []
    changes, answers = [[] for _ in range(lanes)], [[] for _ in range(lanes)]

    async def watch():
        nonlocal now
        old = int(dut.uo_out.value)
        while True:
            await RisingEdge(dut.clk)
            now += 1
            await FallingEdge(dut.clk)
            new = int(dut.uo_out.value)
            for k in range(lanes):
                if (old ^ new) >> k & 1:
                    answers[k].append((now, new >> k & 1))
            old = new

    async def toggle(k):
        rng, level = random.Random(k), 0
        for _ in range(edges):
            await ClockCycles(dut.clk, rng.randrange(*gaps))
            await Timer(rng.randrange(1, 20), unit="ns")                        # anywhere inside the clock
            level ^= 1
            p.set_ui(k, level)
            changes[k].append((now, level))
        await ClockCycles(dut.clk, 50)

    async def host():
        while busy:
            await p.push(len(sent), tries=20)
            sent.append(len(sent) + lanes)                                      # each lane adds one

    watching, talking = cocotb.start_soon(watch()), cocotb.start_soon(host()) if talk else None
    for task in [cocotb.start_soon(toggle(k)) for k in range(lanes)]:
        await task
    busy, tokens = False, len(p.outq)
    if talking:
        await talking
        for _ in range(20):
            await p.poll()
        assert p.outq == [(TAGS["DATA"], n) for n in sent]
    watching.cancel()
    for given, seen in zip(changes, answers):                                   # one answer for each change
        assert [level for _, level in given] == [level for _, level in seen]
    return [[b - a for (a, _), (b, _) in zip(given, seen)] for given, seen in zip(changes, answers)], tokens


@cocotb.test()
async def rule_loaded_alone(dut):
    p = await begin(dut, firmware(full=False))
    clocks, _ = await react(dut, p, edges=200, talk=False)
    assert Counter(clocks[0]) == {7: 200}


@cocotb.test()
@cocotb.parametrize(lanes=[1, 2])
async def rule_in_a_full_lane(dut, lanes):
    """Every rule fires, again and again. The ring only comes round if a rule fires in each of its states, the routine
    only starts again through its rule, and each token needs the rule that passes it on."""
    p = await begin(dut, firmware(lanes))
    before = await progress(p, lanes)
    clocks, tokens = await react(dut, p, lanes)
    after = await progress(p, lanes)
    work = [[y - x for x, y in zip(a, b)] for a, b in zip(before, after)]
    dut._log.info(f"full lanes: {lanes}, clocks {[dict(Counter(c)) for c in clocks]}, tokens {tokens}, "
                  f"[turns, turns with O1 full, passes] {work}")
    assert [Counter(c) for c in clocks] == [{7: 400}] * lanes
    assert tokens >= 15
    for turns, held, passes in work:
        assert turns >= 2000 and 0 < held < turns / 2 and passes >= 30


@cocotb.test()
async def without_urgent(dut):
    """A waiting routine step goes first. It takes one clock, and the next step comes three clocks later at the
    earliest, so the rule never waits longer."""
    p = await begin(dut, firmware(urgent=False))
    clocks, _ = await react(dut, p)
    dut._log.info(f"not urgent: clocks {dict(Counter(clocks[0]))}")
    assert set(clocks[0]) == {7, 8}


@cocotb.test()
@cocotb.parametrize(above=[1, 2, 3])
async def each_ready_rule_above_takes_one_clock(dut, above):
    p = await begin(dut, firmware(above=above))
    clocks, _ = await react(dut, p, edges=200, gaps=(20, 100))
    assert Counter(clocks[0]) == {7 + above: 200}


@cocotb.test()
async def waits_for_a_free_output(dut):
    """The host reads the same output. Until it takes the first token, the rule cannot send a second."""
    p = await begin(dut, firmware(full=False, more="connect HOST_OUT <- L0.O0"))
    for level, seen in ((1, 1), (0, 1)):
        p.set_ui(0, level)
        await ClockCycles(dut.clk, 200, rising=False)
        assert int(dut.uo_out.value) & 1 == seen
    assert await p.pop() == (TAGS["DATA"], 1)
    await ClockCycles(dut.clk, 20, rising=False)
    assert not int(dut.uo_out.value) & 1
