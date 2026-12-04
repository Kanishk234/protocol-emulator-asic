"""Runtime lane coverage bins; stimulus construction alone never earns a hit."""
import itertools
import json
from pathlib import Path


class LaneCoverage:
    def __init__(self, fields, *, call_op, input_sources, output_dests):
        self.fields = fields
        self.call_op, self.input_sources, self.output_dests = call_op, input_sources, output_dests
        self.domains = {
            'slot_fields': set(itertools.product(*(range(1 << fields[n][1])
                for n in ['OP','DST','ASRC','BSEL']))),
            'tag_head_enable': set(itertools.product(range(2), range(2))),
            'ready_count': set(range(1, 13)),
            'priority_winner': set(range(12)),
            'urgent_waiting_routine': set(itertools.product(range(2), range(2))),
            'implicit_block': {'input', 'output', 'call_busy', 'pending_flag'},
        }
        self.hits = {name: set() for name in self.domains}
        self.samples = self.fires = 0

    def field(self, word, name):
        bit, width = self.fields[name]
        return (word >> bit) & ((1 << width)-1)

    def sample(self, *, words, ready, selected, fire, flags, pending,
               input_available, output_free, waiting, evaluating):
        self.samples += 1
        if not 0 <= ready < (1 << 12) or not 0 <= selected < (1 << 12):
            raise ValueError('Invalid scheduler mask')
        if bool(selected) != bool(fire) or selected & (selected-1) or selected & ~ready:
            raise ValueError('Observed invalid native selection')
        if evaluating:
            for i, word in enumerate(words):
                if not self.field(word, 'V'):
                    continue
                if self.field(word, 'SE') and self.field(word, 'SV') != flags['state']:
                    continue
                fm = self.field(word, 'FM')
                if (flags['value'] ^ self.field(word, 'FV')) & fm:
                    continue
                if fm & pending and not (ready >> i & 1):
                    self.hits['implicit_block'].add('pending_flag')
                source, dest, op = (self.field(word, name) for name in ['ASRC', 'DST', 'OP'])
                if source in self.input_sources and not (input_available >> self.input_sources.index(source) & 1):
                    self.hits['implicit_block'].add('input')
                if op != self.call_op and dest in self.output_dests and not (output_free >> self.output_dests.index(dest) & 1):
                    self.hits['implicit_block'].add('output')
                if op == self.call_op and flags['value'] & 8:
                    self.hits['implicit_block'].add('call_busy')
        if not fire:
            return
        index = selected.bit_length()-1
        word = words[index]
        self.fires += 1
        self.hits['slot_fields'].add(tuple(self.field(word, n) for n in ['OP', 'DST', 'ASRC', 'BSEL']))
        self.hits['tag_head_enable'].add(tuple(self.field(word, n) for n in ['TE', 'HE']))
        self.hits['ready_count'].add(ready.bit_count())
        self.hits['priority_winner'].add(index)
        self.hits['urgent_waiting_routine'].add((self.field(word, 'U'), int(waiting)))

    def write(self, path, source_sha256):
        rows = {}
        for name, domain in self.domains.items():
            rows[name] = dict(hit=len(self.hits[name]), total=len(domain),
                missing=sorted(domain-self.hits[name]), hit_bins=sorted(self.hits[name]))
        result = dict(scope='Observed native lane EVAL selections and stalls; encoded '
            'slot cross includes reserved DST7/BSEL3 alias behavior. Not full functional closure.',
            samples=self.samples, accepted_fires=self.fires, groups=rows,
            source_sha256=source_sha256,
            unimplemented_groups=['channels', 'pin_units', 'rotation', 'protocols'],
            phase4_gate_complete=False)
        Path(path).write_text(json.dumps(result, indent=2)+'\n')
        return result
