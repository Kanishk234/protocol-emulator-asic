import unittest
from host.rolling_core import EndOfArm, StreamFault, open_uart_ring


class Bus:
    def __init__(self):
        self.epoch = 7
        self.commit = self.released = 125
        self.flags = 0
        self.acks = []
        self.reads = []
        self.fail = False
        self.reset_on_read = False

    def read(self, addr, count):
        self.reads.append((addr, count))
        if addr == 0x80a0:
            return [self.commit, self.released, self.epoch]
        if addr == 0x10:
            return [self.flags]
        if self.reset_on_read:
            self.epoch += 1
        return list(range(addr - 0x8020, addr - 0x8020 + count))

    def push(self, value, tag):
        self.acks.append((value, tag))
        if self.released < value <= self.commit:
            self.released = value
        if self.fail:
            raise OSError("lost response after successful ACK")
        return True


class RollingTest(unittest.TestCase):
    def setUp(self):
        self.bus = Bus()
        self.reader = open_uart_ring(self.bus, arm_id=7, burst=8)

    def test_wait_for_available_and_split_wrap(self):
        self.assertIsNone(self.reader.read())
        self.bus.commit = 134
        batch = self.reader.read()
        self.assertEqual(batch.words, (125, 126, 127, 0, 1, 2, 3, 4))
        self.assertIn((0x809d, 3), self.bus.reads)
        self.assertIn((0x8020, 5), self.bus.reads)
        with self.assertRaises(StreamFault):
            self.reader.read()
        self.assertFalse(self.reader.release_accepted(batch))
        self.assertTrue(self.reader.release_accepted(batch))
        self.assertEqual(self.bus.acks, [(133, 1)])
        self.assertEqual(self.reader.read().words, (5,))

    def test_ack_outcome_unknown_and_confirmed(self):
        self.bus.commit = 126
        batch = self.reader.read()
        self.bus.fail = True
        with self.assertRaises(OSError):
            self.reader.release_accepted(batch)
        self.assertTrue(self.reader.release_accepted(batch))
        self.assertEqual(self.bus.acks, [(126, 1)])

    def test_epoch_change_during_read(self):
        self.bus.commit = 126
        self.bus.reset_on_read = True
        with self.assertRaises(StreamFault):
            self.reader.read()
        self.assertEqual(self.bus.acks, [])

    def test_overrun_and_invalid_metadata(self):
        self.bus.flags = 1
        with self.assertRaises(StreamFault):
            self.reader.read()
        self.bus.flags = 0
        self.bus.commit = 125 + 129
        with self.assertRaises(StreamFault):
            self.reader.read()

    def test_invalid_raw_frame_width_fails_before_release(self):
        self.bus.commit = 126
        read = self.bus.read
        self.bus.read = lambda addr, count: ([0x400] if addr == 0x809d else read(addr, count))
        with self.assertRaises(StreamFault):
            self.reader.read()
        self.assertFalse(self.bus.acks)

    def test_no_ack_before_acceptance_and_wrong_batch(self):
        self.bus.commit = 126
        batch = self.reader.read()
        with self.assertRaises(ValueError):
            self.reader.release_accepted(None)
        self.assertFalse(self.bus.acks)
        self.assertEqual(batch.epoch, 7)



class BudgetTest(unittest.TestCase):
    def test_steady_loop_full_spi_budget_including_status_and_ack(self):
        def batch_cost(n):
            bus = Bus()
            bus.commit = bus.released = 120
            reader = open_uart_ring(bus, arm_id=7, burst=n)
            bus.reads.clear()
            bus.commit += n
            batch = reader.read(min_words=n)
            succeeded = reader.release_accepted(batch)
            self.assertFalse(succeeded)
            self.assertTrue(reader.release_accepted(batch))
            self.assertEqual(bus.acks, [(120+n, 1)])
            # Per existing bench measurement: 273 command/CS clocks + 128 per
            # word. ACK readiness one one-word read; one write is >=320 shift
            # clocks, provision another 17 cycles framing (not measured).
            return sum(273+128*count for _, count in bus.reads) + 401 + 337

        self.assertGreater(batch_cost(16), 16*240)
        self.assertGreater(batch_cost(32), 32*240)
        self.assertLess(batch_cost(64), 64*240)

    def test_sparse_returns_only_at_minimum_or_age_override(self):
        bus = Bus()
        bus.commit = 126
        reader = open_uart_ring(bus, arm_id=7)
        self.assertIsNone(reader.read(min_words=8))
        self.assertEqual(reader.read(min_words=1).words, (125,))

    def test_capture_sequence_ceiling_cannot_wrap_within_arm(self):
        bus = Bus()
        bus.commit = 65535
        bus.released = 65534
        reader = open_uart_ring(bus, arm_id=7)
        batch = reader.read()
        self.assertFalse(reader.release_accepted(batch))
        self.assertTrue(reader.release_accepted(batch))
        self.assertTrue(reader.ended)
        with self.assertRaises(EndOfArm):
            reader.read()
        bus.commit = bus.released = 0
        with self.assertRaises(StreamFault):
            reader.read()

if __name__ == '__main__':
    unittest.main()
