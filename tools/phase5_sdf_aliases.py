"""Alias escaped flat instance names identically in scratch Verilog and SDF."""
import argparse
import json
from pathlib import Path
import re


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("netlist", type=Path)
    parser.add_argument("sdf", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    netlist = args.netlist.read_text()
    sdf = args.sdf.read_text()
    instances = re.findall(r"(?m)^\s*\(INSTANCE ([^\s()]+)\)$", sdf)
    for endpoints in re.findall(r"(?m)^\s*\(INTERCONNECT ([^\s()]+ [^\s()]+)", sdf):
        instances.extend(token.rpartition(".")[0] for token in endpoints.split())
    escaped = sorted({name for name in instances if "\\" in name})
    aliases = {name: f"phase5_sdf_inst_{index:04d}" for index, name in enumerate(escaped)}
    if not aliases or "phase5_sdf_inst_" in netlist or "phase5_sdf_inst_" in sdf:
        parser.error("expected escaped SDF instances and an unused alias prefix")
    verilog_aliases = {"\\" + name.replace("\\", ""): alias for name, alias in aliases.items()}
    if len(verilog_aliases) != len(aliases):
        parser.error("multiple SDF names resolve to one Verilog instance")

    declaration = re.compile(r"(?m)^(\s*\w+[ \t]+)(\\[^\s]+)(?=[ \t]+\()")
    counts = dict.fromkeys(verilog_aliases, 0)

    def rename_declaration(match):
        name = match[2]
        if name not in verilog_aliases:
            return match[0]
        counts[name] += 1
        return match[1] + verilog_aliases[name]

    netlist = declaration.sub(rename_declaration, netlist)
    unmatched = [name for name, count in counts.items() if count != 1]
    if unmatched:
        parser.error(f"expected exactly one declaration for {unmatched[:5]}")

    def rename_sdf_token(match):
        token = match[0]
        instance, separator, port = token.rpartition(".")
        if separator and instance in aliases:
            return aliases[instance] + separator + port
        return aliases.get(token, token)

    sdf = re.sub(r"[^\s()]+", rename_sdf_token, sdf)
    if re.search(r"(?m)^\s*\((?:INSTANCE|INTERCONNECT) [^\n]*\\\.", sdf):
        parser.error("an escaped timing endpoint was left unresolved")

    args.output.mkdir(parents=True, exist_ok=True)
    (args.output / "netlist.v").write_text(netlist)
    (args.output / "typ.sdf").write_text(sdf)
    (args.output / "aliases.json").write_text(json.dumps(aliases, indent=2) + "\n")


if __name__ == "__main__":
    main()
