"""What the host's SPI pins must do, clock by clock (ARCHITECTURE.md §9), worked out from the pin levels and the model.

random_programs drives the model with the writes and takes that this class finds, not with the chip's own strobes, and
compares MISO and IRQ with it after every clock. So a fault in the host block can not reach the model and hide there.

Timing: a pin is seen two clocks later (synchroniser). A word is fetched at the last SCK rise before its first bit. MISO
changes after SCK falls. A read of the SRAM uses the host's clock of the memory rotation (time mod 4 = 3).
"""
import tripwire_spec as S

HM = {name: base for name, (base, _) in S.HOST_MAP.items()}
WORDS = S.HOST_LANE_WORDS


def block(name, address):
    base, words = S.HOST_MAP[name]
    return address - base if base <= address < base + words else None


class HostLink:
    def __init__(self):
        self.pins = [(1, 0, 0), (1, 0, 0)]          # (CS_n, SCK, MOSI) of the last two clocks
        self.sck = 0
        self.write = self.take = None               # in this clock: the word that is written, a HOST_OUT take
        self.miso = (0, 1)                          # level, known
        self.irq = 0
        self.shift = (0, 0xFFFF)                    # word, mask of the bits that the specification defines
        self.bits = self.value = self.address = 0
        self.writing = self.pending = False
        self.status = None                          # HOST_OUT had a token at the last host_status read of this burst
        self.sram, self.sram_word = None, 0         # (address, first clock) of an SRAM read that waits
        self.reads = 0

    def word(self, chip, view, address):
        """(value, defined bits) of a host read in this clock. `view` is the state after the last clock."""
        port, hin = chip.fabric.ports["HOST_OUT"], chip.fabric.producers["HOST_IN"]
        available, free = bool(port.avail()), bool(hin.free() and hin._load is None)
        if address == HM["host_status"]:
            tag = port.head()[0] if available else 0
            return available << 15 | free << 14 | tag, 0xFFFF if available else 0xFFFC
        if address == HM["host_out"]:
            return (port.head()[1], 0xFFFF) if available else (0, 0)
        if address == HM["irq_status"]:
            return self.irq_status(chip), 0xFFFF
        if block("sram", address) is not None:
            return self.sram_word, 0xFFFF
        i = block("lanes", address)
        if i is not None:
            lane, i = divmod(i, S.HOST_LANE_STRIDE)
            if i >= len(WORDS):
                return 0, 0xFFFF
            words = view["lanes"][lane]["debug"]
            get = lambda name: words[WORDS.index(name)]
            known = True
            if WORDS[i] == "rir":
                known = get("rir_status") >> 15
            elif WORDS[i][0] in "io" and WORDS[i][2:3] == "_":  # a token word means something only with a token
                known = get("channels") >> {"i0": 0, "i1": 1, "o0": 3, "o1": 5}[WORDS[i][:2]] & 1
            return words[i], 0xFFFF if known else 0
        return chip.host_read(address), 0xFFFF

    @staticmethod
    def irq_status(chip):
        port, hin = chip.fabric.ports["HOST_OUT"], chip.fabric.producers["HOST_IN"]
        status = sum(bool(u.flags["OVERRUN"] or u.flags["LATE"]) << i for i, u in enumerate(chip.pins))
        status |= bool(port.avail()) << S.HOST_IRQ_BITS["host_out"]
        status |= bool(hin.free() and hin._load is None) << S.HOST_IRQ_BITS["host_in"]
        return status | any(p.dropped for p in chip.fabric.ports.values()) << S.HOST_IRQ_BITS["dropped"]

    def clock(self, pins, chip, view):
        """One clock edge. Call before the model gets this clock's write and take. Afterwards `write`, `take`, `miso`
        and `irq` are those of the next clock."""
        csn, sck, mosi = self.pins[1]
        self.pins = [pins, self.pins[0]]
        rise, fall, self.sck = sck and not self.sck, self.sck and not sck, sck
        irq = int(bool(self.irq_status(chip) & chip.irq_en))
        if self.sram and chip.cycle % 4 == 3 and chip.cycle >= self.sram[1]:
            self.sram_word, self.sram = chip.sram.mem[self.sram[0]], None
        write = take = None
        if csn:
            self.bits, self.miso, self.shift, self.pending, self.status = 0, (0, 1), (0, 0xFFFF), False, None
        elif rise:
            self.bits += 1
            self.value = (self.value << 1 | mosi) & 0xFFFF
            data = self.bits - 24
            if self.bits == 8:
                self.writing = bool(self.value >> 7 & 1)
            elif data == 0:
                self.address = self.value
                if not self.writing:
                    self.request(chip.cycle + 2)
            elif self.writing and data > 0 and data % 16 == 0:
                write, self.address = (self.address, self.value), self.address + 1 & 0xFFFF
            elif not self.writing and data >= 8 and data % 16 == 8:
                take = self.pending and data > 8
                available = bool(chip.fabric.ports["HOST_OUT"].avail())
                self.shift = self.word(chip, view, self.address)
                self.reads += 1
                self.pending = self.address == HM["host_out"] and available and self.status is not False
                self.status = available if self.address == HM["host_status"] else None
                self.address = self.address + 1 & 0xFFFF
                self.request(chip.cycle + 3)
        elif fall:
            value, known = self.shift
            self.miso, self.shift = (value >> 15, known >> 15), (value << 1 & 0xFFFF, known << 1 & 0xFFFF | 1)
        self.write, self.take, self.irq = write, take, irq

    def request(self, first):
        i = block("sram", self.address)
        if i is not None:
            self.sram = i, first
