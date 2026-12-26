#!/usr/bin/env python3
"""Turn LibreLane's delay file (SDF) into a plain list for path_delays.c.

  python sdf_to_list.py SDF {min,typ,max} OUTPUT      one line for each path: instance input output rise fall (ns)

Icarus's own SDF reader searches all cells for each entry and does not finish on this chip. The list keeps:
- every cell path. If a path has several entries that depend on the other inputs, the slowest one counts;
- every wire delay, added to the paths of the input that the wire feeds (the slower of its two edges);
- for the SRAM, whose model has one path for the whole output word, the slowest bit.
Lost: the last bit of wire into pins that start no path (D of a flop, SRAM inputs), and setup and hold checks, which
Icarus does not support. Static timing covers those.
"""
import re
import sys


def main():
    source, pick, output = sys.argv[1], {'min': 0, 'typ': 1, 'max': 2}[sys.argv[2]], sys.argv[3]
    delay = re.compile(r'\((?:([-\d.]+):([-\d.]+):([-\d.]+))?\)')
    values = lambda text: [float(m[pick + 1]) if m[1] else None for m in delay.finditer(text)]
    wire, paths, instance = {}, {}, ''
    for line in open(source):
        line = line.strip()
        if line.startswith('(INTERCONNECT '):
            _, _, to, rest = line.split(' ', 3)
            wire[to.replace('\\', '')] = max(values(rest))
        elif line.startswith('(INSTANCE'):
            instance = line[9:].strip(' )').replace('\\', '')
        elif '(IOPATH ' in line:
            m = re.search(r'\(IOPATH (\(\w+ (\S+)\)|\S+) (\S+) (.*)', line)
            key = instance, m[2] or m[1], m[3].split('[')[0]
            rise, fall = (values(m[4]) * 2)[:2]
            if rise is None or fall is None:                # the reset pin of a flop: only one edge, and tied off
                continue
            old = paths.get(key, (0, 0))
            paths[key] = max(old[0], rise), max(old[1], fall)
    used = set()
    with open(output, 'w') as out:
        for (name, a, b), (rise, fall) in paths.items():
            extra = wire.get(f'{name}.{a}', 0)
            used.add(f'{name}.{a}')
            out.write(f'{name} {a} {b} {rise + extra:.3f} {fall + extra:.3f}\n')
    lost = [v for pin, v in wire.items() if pin not in used and not pin.startswith('ANTENNA')]
    print(f'{len(paths)} paths, {len(wire)} wires, {len(lost)} wires into pins without a path '
          f'(largest {max(lost, default=0):.3f} ns)')


if __name__ == '__main__':
    main()
