"""Regenerate only in temporary storage. Bind the input closure before imports."""

import json
import re
import sys
from hashlib import sha256
from pathlib import Path

HERE = Path(__file__).resolve().parent
PIN = "8d2a95c3ae624690077c06562ee2ba42d78a7b0b"
IMAGE = "31cd04b388f486898f329b1d285a46d8e805b57fe04520c3734da9163829bfa8"
MANIFEST = "docs/reports/phase4_i2c_read_pad_owners.json"
MANIFEST_SHA = "a050e8ccfb6d6be7ae337d67c91e5f52461c255fc49da68acdd93b0f7a072a90"
SERVICE = "220d2c8fd29eecfacbca5bb7ac832766a69941701dadf97c027444bd61fbe481"
BENCH = "b1fd470a76a68a289289fc85000037cb6a24ecb54cbd6e3a3a0904c9acbd2b92"
OWNER = "97b6b02517e15b61d7bc35c2524ac73f609de96530ad3d5cd2caeae002cd026e"
NATIVE = "9b90ff4c574eac58729a5fefebcce941369244d8ec77e0b42630fc9bc351261f"


def read_exact(path, digest):
    blob = path.read_bytes()
    if sha256(blob).hexdigest() != digest:
        raise ValueError(f"pin mismatch: {path.name}")
    return blob


def snapshot(repo, stage):
    # No checkout scripts, including their imports, run before the copy is checked.
    manifest = repo / MANIFEST
    if manifest.resolve() != manifest or not manifest.is_file():
        raise ValueError("missing or redirected manifest")
    sources = json.loads(read_exact(repo / MANIFEST, MANIFEST_SHA))["source_sha256"]
    if len(sources) != 79:
        raise ValueError("unexpected source closure")
    sources["scripts/ci/ack_cover_trace.py"] = (
        "79ff10ec664bf953ff399fbbf901f4e3f6d5d5d46916b392181eece92542f6a5"
    )
    sources["scripts/formal_i2c_guard_service.py"] = (
        "679cc6d2b5c45a80be43e02adacc952baee614df636cd1e5dcfcc1f22a91d85c"
    )
    for name, digest in sources.items():
        src = repo / name
        if src.resolve() != src or not src.is_file():
            raise ValueError(f"missing or redirected source: {name}")
        target = stage / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(read_exact(src, digest))


def folder_hash(folder):
    hashes = {p.name: sha256(p.read_bytes()).hexdigest() for p in folder.iterdir()}
    return sha256(json.dumps(hashes, sort_keys=True).encode()).hexdigest()


def once(s, a, b):
    if s.count(a) != 1:
        raise ValueError(f"anchor not unique: {a}")
    return s.replace(a, b)


def compose(owner, template):
    # Substitute the real memory lane/ROM, never a forced take or synthetic reply.
    a = "    function [15:0] initial_word;"
    b = "    reg prior_running=0;"
    lane = template[template.index(a) : template.index(b)]
    a = "    // Cold native-L1 interface theorem:"
    b = "    reg prior_memory_release=0,"
    text = (
        owner[: owner.index(a)]
        + """
    // Native L1 plus compiled one-clock ROM. Ghosts only observe prefix.
    reg [1:0] memory_stage=0;
    reg response_due=0,first_reply_published=0,first_cache_consumed=0;
    wire memory_free=!memory_valid[0] || released[6];
    wire first_reply=memory_load[0] && !first_reply_published;
"""
        + lane
        + owner[owner.index(b) :]
    )
    # Do not let Icarus attach a procedural else to an immediate assertion.
    text, count = re.subn(
        r"^( +(?:else )?if\(.*?\)) (assert\(.*?\);)(?=\n +else\b)",
        r"\1 begin \2 end",
        text,
        flags=re.M,
    )
    if count != 8:
        raise ValueError("unexpected conditional observer count")
    text = once(
        text,
        "    wire running=active && !done;",
        """    // Keep the original prefix DONE, monitors and all hardware through that endpoint.
    (* keep *) reg terminal=0;
    (* keep *) reg [4:0] reply_age=0;
    (* anyconst, keep *) reg nack;
    (* anyconst, keep *) reg extra_high;
    wire running=active;
    reg post_head=0;
    always @(posedge clk) post_head<=terminal;
    wire response_high=reply_age>=4 && reply_age<(extra_high?9:8);
    parameter FAULT=0;
""",
    )
    text = once(
        text,
        "(* anyconst *) reg [7:0] address;",
        "(* keep *) wire [7:0] address=8'ha1;",
    )
    text = once(text, "wire raw_scl=phase", "wire raw_scl=done ? response_high : phase")
    text = once(
        text,
        "wire master_sda=phase",
        "wire master_sda=(done && reply_age!=0) ? (post_head ? 1'b1 : nack) : phase",
    )
    text = once(text, "else if(running) begin", "else if(running && !done) begin")
    # Faults affect only the generated fixture's interconnect.
    text = once(
        text,
        "    trw_fabric fabric(",
        """    wire [1:0] fabric_take=(FAULT==2 && terminal && !post_head) ? {1'b0,memory_take[0]} : memory_take;
    trw_fabric fabric(""",
    )
    text = once(
        text, "command_take,memory_take,lane_take", "command_take,fabric_take,lane_take"
    )
    text = once(
        text,
        "memory_token,lane_token,54'd0",
        "memory_token,lane_token[35:19],(lane_token[18] ^ (done && FAULT==1)),lane_token[17:0],54'd0",
    )
    text = (
        text[: text.index("        cover(done && is_read")]
        + "    end\n\n"
        + (HERE / "response.svh").read_text()
    )
    if sha256(text.encode()).hexdigest() != SERVICE:
        raise ValueError("composed harness differs from reviewed directed fixture")
    return text


def generate(repo, root):
    stage = root / "inputs"
    snapshot(repo, stage)
    sys.path[:0] = [str(stage / "scripts"), str(stage / "tools")]
    from formal_i2c_first_ack import generate as native
    from formal_i2c_read_pad_owners import prepare
    from tripc.response import compiled_image_hash

    run = root / "owner"
    template = root / "native"
    image, _ = prepare(run)
    other, _ = native(template)
    if compiled_image_hash(image) != IMAGE or image != other:
        raise ValueError("unexpected compiled image")
    if folder_hash(run) != OWNER or folder_hash(template) != NATIVE:
        raise ValueError("unexpected intermediate fixture")
    path = run / "service.sv"
    path.write_text(compose(path.read_text(), (template / "service.sv").read_text()))
    (run / "bench.sv").write_bytes(read_exact(HERE / "bench.sv", BENCH))
    return run, image["sram"]
