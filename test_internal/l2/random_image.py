"""Random legal programs for test_random_programs.py.

Each episode gets random slots in both lanes, a random SRAM (entry table, routine words, data), random
constants and registers, and random channel wiring. Pin settings and pad owners come from one of the
programs in programs/, so they are always legal and cover the modes that firmware really uses.
Encodings come from the generated spec tables. Nothing here reads src/.
"""

import pathlib
import random

import tripwire_spec as S
from tripc.compiler import compile_file

ROOT = pathlib.Path(__file__).resolve().parents[2]
ENTRY_WORDS = 32
SRAM_WORDS = S.HOST_MAP["sram"][1]
OP_CALL = S.OPS["CALL"]
INPUTS = (S.ASRC["I0"], S.ASRC["I1"])
COMMANDS = tuple(S.PIN_CMD.values())


def pin_setups():
    """{program name: (registers of U0-U3, owners by pad)}"""
    setups = {}
    for path in sorted((ROOT / "programs").glob("*.trw")):
        image, _ = compile_file(path, None)
        regs = [[int(word, 16) for word in image["pin_regs"][f"U{u}"]] for u in range(4)]
        setups[path.stem] = (regs, dict(image["own"]))
    return setups


def random_slot(rng):
    """One slot with every field legal (ISA.md section 4). About one in eight is empty."""
    if rng.random() < 0.125:
        return 0
    source = rng.choice((*INPUTS, *INPUTS, *S.ASRC.values()))
    takes_input = source in INPUTS
    f = {"V": 1, "U": rng.random() < 0.15, "ASRC": source, "OP": OP_CALL if rng.random() < 0.15 else rng.randrange(16)}
    if rng.random() < 0.5:
        f.update(SE=1, SV=rng.randrange(4))
    if rng.random() < 0.7:
        f.update(NSE=1, NS=rng.randrange(4))
    if rng.random() < 0.4:
        f.update(FM=1 << rng.randrange(4), FV=rng.randrange(16))
        f["FV"] &= f["FM"]
    if takes_input:
        f["DQ"] = rng.random() < 0.8
        if rng.random() < 0.3:
            f.update(TE=1, TAG=rng.randrange(4))
        if rng.random() < 0.3:
            f.update(HE=1, HV=rng.randrange(2), HS=rng.randrange(2))
        f["KT"] = rng.random() < 0.3
    f["DST"] = rng.choice((*S.DST.values(), S.DST["O0"], S.DST["O1"]))
    f["BSEL"] = rng.choice(tuple(S.BSEL.values()))
    f["IMM"] = rng.randrange(256)
    f["OT"] = rng.randrange(4)
    if f["OP"] == OP_CALL:
        f.update(DST=S.DST["none"], IMM=rng.randrange(ENTRY_WORDS))
    elif rng.random() < 0.4:
        f.update(DFE=1, DF=rng.randrange(3))
    word = 0
    for name, value in f.items():
        lsb, width = S.SLOT_FIELDS[name]
        assert 0 <= int(value) < 1 << width
        word |= int(value) << lsb
    return word


def random_routine_word(rng):
    """One defined routine word (ISA.md section 5)."""
    if rng.random() < 0.45:
        op = rng.choice([code for code in S.OPS.values() if code != OP_CALL])
        immediate = rng.randrange(2)
        fields = {"op": op, "rd": rng.randrange(4), "ra": rng.randrange(4), "bs": immediate,
                  "b": rng.randrange(64 if immediate else 4)}
        layout, word = S.ROUTINE_ALU_FIELDS, 0
    else:
        kind = rng.choices(list(S.ROUTINE_CTRL), weights=[KIND_WEIGHT[k] for k in S.ROUTINE_CTRL])[0]
        code, layout = S.ROUTINE_CTRL[kind]
        fields = {name: rng.randrange(1 << (msb - lsb + 1)) for name, (msb, lsb) in layout.items()}
        if kind == "LDIH":
            fields["imm"] &= 0x3F
        elif kind == "BR":
            fields["cond"] = rng.choice(tuple(S.BR_COND.values()))
        elif kind == "SYS":
            name = rng.choice(tuple(S.SYS))
            limit = {"NOP": 1, "RET": 1, "SETST": 16, "GETK": 16}.get(name, 4)
            fields.update(fn=S.SYS[name], arg=rng.randrange(limit))
        word = 1 << 15 | code << S.ROUTINE_CTRL_SUB[1]
    for name, (msb, lsb) in layout.items():
        word |= fields[name] << lsb
    return word


KIND_WEIGHT = {"LDI": 2, "LDIH": 1, "BR": 2, "DJNZ": 1, "LD": 2, "ST": 2, "OUT": 2, "SYS": 4}


def random_token(rng):
    """(tag, data): half are pin commands, so the pin units do work."""
    if rng.random() < 0.5:
        return S.TAGS["CTRL"], rng.choice(COMMANDS) << 12 | rng.randrange(rng.choice((4, 64, 4096)))
    return rng.randrange(4), rng.randrange(1 << 16)


class Episode:
    """Everything that defines one run. The same seed always gives the same episode."""

    def __init__(self, seed, setups):
        self.rng = rng = random.Random(seed)
        self.seed = seed
        self.pins = rng.choice(sorted(setups))
        self.pin_regs, self.owners = setups[self.pins]
        self.slots = [[random_slot(rng) for _ in range(12)] for _ in range(2)]
        self.constants = [[random_token(rng)[1] for _ in range(4)] for _ in range(2)]
        self.registers = [[rng.randrange(1 << 16) for _ in range(4)] + [rng.randrange(4)] for _ in range(2)]
        self.sram = [rng.randrange(ENTRY_WORDS, SRAM_WORDS) for _ in range(ENTRY_WORDS)]
        self.sram += [random_routine_word(rng) for _ in range(SRAM_WORDS - ENTRY_WORDS)]
        self.ports = {}
        for consumer in S.FABRIC_CONSUMERS:
            sources = S.LEGAL_SOURCES[consumer]
            accept = 15 if rng.random() < 0.7 else rng.randrange(1, 16)
            self.ports[consumer] = (rng.randrange(len(sources)), rng.random() < 0.9, rng.random() < 0.25, accept)
        self.run = rng.choice((1, 2, 3, 3, 3, 3))
        self.toggle = [rng.choice((0.3, 0.1, 0.03, 0.01, 0.002)) for _ in range(16)]
