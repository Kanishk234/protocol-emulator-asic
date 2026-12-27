// Replays recorded random programs on two chips side by side: the good one, and the same chip with one planted fault.
//   replay FAULT,FAULT,... TRACE...      for each fault: "<number> <trace> <clock>" of the first difference, or "<number> -"
// The model agreed with the good chip in every clock that is compared (flag 1 of the trace, see test_random_programs.py).
// Compared are the same values as there: `probe` has the internal ones, without those that mean nothing.
// A TRACE that ends in .rpl is a recording of a chip test (fpga/pynq-z2/recordings, unpacked). It has the pads only (flag 8).
#include <cstdio>
#include <cstdint>
#include <cstdlib>
#include <cstring>
#include <memory>
#include <vector>
#include "Vtt_um_tripwire.h"
#include "verilated.h"

typedef std::vector<unsigned char> Bytes;
static const size_t WORDS = sizeof(Vtt_um_tripwire::probe) / 4;

static Bytes load(const char *path) {
    Bytes data;
    unsigned char block[65536];
    FILE *file = fopen(path, "rb");
    if (!file) { fprintf(stderr, "no trace %s\n", path); exit(2); }
    for (size_t n; (n = fread(block, 1, sizeof block, file)) > 0;) data.insert(data.end(), block, block + n);
    fclose(file);
    size_t length = strlen(path);
    if (length < 4 || strcmp(path + length - 4, ".rpl")) return data;
    Bytes clocks;                                            // one word for each run of equal clocks, see gl_replay/replay.cpp
    for (size_t i = 0; i + 8 <= data.size(); i += 8) {
        uint64_t word;
        memcpy(&word, &data[i], 8);
        const unsigned char flags = (word >> 40 & 3) | 4 | 8, oe = word >> 32;
        const unsigned char record[6] = {flags, (unsigned char)word, (unsigned char)(word >> 8), (unsigned char)(word >> 16),
                                         (unsigned char)(word >> 24 & oe), oe};
        for (uint64_t left = word >> 43; left; left--) clocks.insert(clocks.end(), record, record + 6);
    }
    return clocks;
}

struct Chip {
    VerilatedContext context;
    std::unique_ptr<Vtt_um_tripwire> top;
    Chip(int fault) : top(new Vtt_um_tripwire(&context)) { top->mutsel = fault; top->ena = 1; top->clk = 0; }
    void inputs(const unsigned char *r) { top->rst_n = r[0] & 1; top->ui_in = r[1]; top->uio_in = r[2]; top->eval(); }
    void clock() { top->clk = 1; top->eval(); top->clk = 0; top->eval(); }
};

int main(int argc, char **argv) {
    std::vector<int> faults;
    for (char *p = strtok(argv[1], ","); p; p = strtok(nullptr, ",")) faults.push_back(atoi(p));
    std::vector<Bytes> traces;
    for (int i = 2; i < argc; i++) traces.push_back(load(argv[i]));
    // The good chip once: its outputs must be those of the recording, and its probe is kept for the comparison.
    std::vector<std::vector<uint32_t>> good(traces.size());
    for (size_t t = 0; t < traces.size(); t++) {
        Chip chip(0);
        for (size_t i = 0; i < traces[t].size(); i += 6) {
            const unsigned char *r = &traces[t][i];
            chip.inputs(r);
            if (r[0] & 2) {
                unsigned char miso = r[0] & 4 ? 0xff : 0xf7;
                if ((chip.top->uo_out ^ r[3]) & miso || (chip.top->uio_out & chip.top->uio_oe) != r[4] || chip.top->uio_oe != r[5]) {
                    fprintf(stderr, "the good chip differs from the recording: trace %zu clock %zu\n", t, i / 6);
                    return 2;
                }
                if (!(r[0] & 8)) for (size_t k = 0; k < WORDS; k++) good[t].push_back(chip.top->probe[k]);
            }
            chip.clock();
        }
    }
    for (int fault : faults) {
        bool found = false;
        for (size_t t = 0; t < traces.size() && !found; t++) {
            Chip chip(fault);
            const uint32_t *expected = good[t].data();
            for (size_t i = 0; i < traces[t].size() && !found; i += 6) {
                const unsigned char *r = &traces[t][i];
                chip.inputs(r);
                if (r[0] & 2) {
                    unsigned char miso = r[0] & 4 ? 0xff : 0xf7;
                    found = (chip.top->uo_out ^ r[3]) & miso || (chip.top->uio_out & chip.top->uio_oe) != r[4]
                         || chip.top->uio_oe != r[5];
                    if (!(r[0] & 8)) {
                        for (size_t k = 0; k < WORDS; k++) found |= chip.top->probe[k] != expected[k];
                        expected += WORDS;
                    }
                    if (found) printf("%d %zu %zu\n", fault, t, i / 6);
                }
                chip.clock();
            }
        }
        if (!found) printf("%d -\n", fault);
        fflush(stdout);
    }
}
