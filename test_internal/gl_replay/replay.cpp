// Play recordings of fpga/pynq-z2/recordings (unpacked) on the gates and compare all 24 outputs on every clock.
// Every flip-flop, latch and memory word starts with a random value, a different one for each recording.
//   replay FILE...      for each file: name, clocks, compared clocks, then "same" or the first clock that differs
#include <cstdint>
#include <cstdio>
#include <cstring>
#include "Vtt_um_tripwire.h"
#include "verilated.h"

int main(int argc, char **argv) {
    int bad = 0;
    for (int f = 1; f < argc; f++) {
        FILE *file = fopen(argv[f], "rb");
        if (!file) { perror(argv[f]); return 2; }
        VerilatedContext context;
        context.randReset(2);
        unsigned seed = 1;
        for (const char *c = argv[f]; *c; c++) seed = seed * 31 + *c;
        context.randSeed(seed % 1000000 + 1);
        Vtt_um_tripwire chip(&context);
        chip.ena = 1; chip.clk = 0;
        uint64_t word = 0;
        long clocks = 0, compared = 0, differs = -1;
        while (differs < 0 && fread(&word, 8, 1, file) == 1) {
            chip.ui_in = word; chip.uio_in = word >> 8; chip.rst_n = word >> 40 & 1;
            for (uint64_t left = word >> 43; left && differs < 0; left--, clocks++) {
                chip.eval();
                if (word >> 41 & 1) {
                    compared++;
                    if (chip.uo_out != (word >> 16 & 255) || chip.uio_out != (word >> 24 & 255) || chip.uio_oe != (word >> 32 & 255))
                        differs = clocks;
                }
                chip.clk = 1; chip.eval();
                chip.clk = 0;
            }
        }
        fclose(file);
        bool whole = word >> 42 & 1;                        // the last word was read
        if (differs >= 0) printf("%s %ld %ld differs at %ld\n", argv[f], clocks, compared, differs);
        else printf("%s %ld %ld %s\n", argv[f], clocks, compared, whole && compared ? "same" : "incomplete");
        fflush(stdout);
        bad |= differs >= 0 || !whole || !compared;
        chip.final();
    }
    return bad;
}
