"""Audit P1 ledgers independently of the SDK."""
from bisect import bisect_left, bisect_right
from hashlib import sha256
import json
from math import ceil
from pathlib import Path
from statistics import median
import sys
from xml.etree import ElementTree


def percentile(data, p):
    return sorted(data)[ceil(len(data)*p/100)-1] if data else None


def verify(row):
    name = row["name"]
    events = row["events"]
    n = len(row["starts"])
    assert row["epoch"] == 771
    assert len(events) == n
    accepted, rejects = [], []
    for i, ((t, word), start) in enumerate(zip(events, row["starts"])):
        assert start <= t < start + 240
        if word is None:
            rejects.append(i)
        else:
            assert word == 512 + 2 * ((37 * i ^ 83 ^ (i >> 8) * 31) & 255)
            accepted.append((t, word))
    stores, commits, releases = [], [], []
    for t, addr, data in row["writes"]:
        if 32 <= addr < 160:
            i = len(stores)
            assert addr == 32 + i % 128
            assert i - (releases[-1][1] if releases else 0) < 128
            assert data == accepted[i][1] and accepted[i][0] < t
            stores.append(t)
        elif addr == 160:
            assert data == len(commits) + 1 == len(stores) and t > stores[-1]
            commits.append(t)
        elif addr == 161:
            assert (releases[-1][1] if releases else 0) < data <= len(commits)
            releases.append((t, data))
    assert len(commits) == len(stores)
    assert row["cursors"] == [len(commits), releases[-1][1] if releases else 0, 771]
    assert row["flags"] == [int(bool(rejects)), 0, 0]
    batches = row["batches"]
    count = 0
    acks = [(begin, int(raw[-4:],16)) for begin, _, addr, raw, _ in row["tx"]
            if raw.startswith("80")]
    for j, batch in enumerate(batches):
        assert batch["start"] == count
        if j:
            assert batches[j-1]["confirmed"] < batch["delivered"]
        for word in batch["words"]:
            assert word == accepted[count][1]
            assert commits[count] < batch["delivered"]
            count += 1
        assert batch["delivered"] <= batch["accepted"]
        if j < len(releases):
            assert acks[j][1] == releases[j][1] == count
            assert batch["accepted"] <= acks[j][0] < releases[j][0]
            if "confirmed" in batch:
                assert releases[j][0] <= batch["confirmed"]
    assert len(acks) == len(releases) <= len(batches)
    if name.startswith(("stress23-", "stress25-", "stress70-")):
        assert rejects, "required overload control did not reject"
        assert rejects[0] == 129 and row["fault"] == "reported capture loss"
        if name.startswith("stress70-"):
            assert len(rejects) == 79 and not batches and not releases
        if name.startswith("stress23-"):
            assert len(rejects) == 31 and count == 48
    elif rejects:
        assert name in ("p1-small", "p1-age") and row["fault"] == "reported capture loss"
    else:
        assert not row["fault"] and count == len(commits) == n
        assert batches[-1]["confirmed"] and releases[-1][1] == n
    if name.endswith("-lost"):
        assert len(row["dropped"]) == 1
    return stores, commits, releases, rejects
def transactions(row, commits, releases):
    """Check wire replies against actual physical accesses and the independent ledger."""
    tx = row["tx"]
    detail = not row["name"].endswith("-minimal")
    assert bool(row["memory"]) == detail
    grants = {}
    last = -1
    host = []
    physical_writes = []
    for owner, req, g, addr, wr, ret in row["memory"]:
        assert last < g and 0 <= g-req <= 3
        assert ret == (None if wr else g+1)
        assert owner in (0, 1, 3)
        assert grants.setdefault(owner, g % 4) == g % 4
        last = g
        if owner == 3:
            assert not wr
            host.append((g, addr))
        if wr:
            physical_writes.append([g, addr])
    if detail:
        assert physical_writes == [w[:2] for w in row["writes"]]
    assert all(32 <= a <= 161 or 163 <= a < 227 for _, a, _ in row["writes"])
    freed = [t for t, _ in releases]
    cursor = [0] + [v for _, v in releases]
    snapshots, payload, confirmations = [], [], {}
    end = row["service"]
    pos = 0
    irq = row["name"].split("-")[1] in ("irq", "both", "lost")
    for j, (a, b, addr, raw, reply) in enumerate(tx):
        data = bytes.fromhex(raw)
        assert int.from_bytes(data[1:3], "big") == addr
        assert len(raw) == len(reply) and end <= a < b
        assert b-a in (64*len(data)+16, 64*len(data)+17)
        assert not any(l <= a < h for l,h in row["windows"])
        end = b
        if addr == 0x6001:
            assert data[0] == 128 and len(data) == 5
            assert tx[j-1][2] == (4 if irq else 0x6004)
            assert int(tx[j-1][4][-4:], 16) & (512 if irq else 16384)
            continue
        assert not data[0] and not any(data[3:]) and len(data) % 2 == 0
        values = [int(reply[i:i+4],16) for i in range(8,len(reply),4)]
        if addr >= 0x8000 and detail:
            k = pos
            while pos < len(host) and host[pos][0] <= b:
                assert host[pos][0] > a
                pos += 1
            assert [m[1] for m in host[k:pos]] == list(
                range(addr-0x8000,addr-0x8000+len(values)+2))
        if addr == 0x80a0:
            commit, released, epoch = values
            assert epoch == row["epoch"] and 0 <= commit-released <= 128
            if detail:
                assert commit == bisect_left(commits,host[k][0])
                assert released == cursor[bisect_left(freed,host[k+1][0])]
            check = tx[j+1]
            assert check[2] in (4, 16)
            snapshots.append((check[1], commit, released))
            if released:
                confirmations.setdefault(released, check[1])
        elif addr in (4,16,0x6004):
            assert len(values) == 1
            if addr != 0x6004 and not row["fault"]:
                assert values[0] & 1 == 0
        else:
            assert 0x8020 <= addr < 0x80a0
            payload.append((j, addr, values))
    if row["fault"]:
        assert tx[-1][2] == 16 and int(tx[-1][4][-4:],16) & 1
    assert len(payload) >= len(row["batches"])
    polls = {p[3]: p for p in row["polls"]}
    assert len(polls) == len(row["polls"])
    for batch in row["batches"]:
        i, words = batch["start"], list(batch["words"])
        assert batch["accepted"] == batch["delivered"]
        poll, minimum, count, _, _ = polls[batch["delivered"]]
        assert (poll, minimum, count) == (batch["poll"], batch["minimum"], i)
        assert minimum <= len(words) <= (16 if row["name"].endswith("-small") else 48)
        j, addr, first = payload.pop(0)
        assert addr == 0x8020 + i % 128
        assert first == words[:128-i%128]
        assert tx[j-2][2] == 0x80a0
        assert int(tx[j-2][4][8:12],16) >= i+len(words)
        if len(first) < len(words):
            other, addr, rest = payload.pop(0)
            assert other == j+1 and addr == 0x8020 and rest == words[len(first):]
            j = other
        assert tx[j+1][2] == 0x80a0 and tx[j+2][2] == 16
        assert tx[j+2][1] == batch["delivered"]
        if "confirmed" in batch:
            assert batch["confirmed"] == confirmations[i+len(words)]
    assert not payload
    if row["name"].startswith("active"):
        frames = row["spi"]["frames"]
        assert len(frames) == 32 and row["spi"]["setup_min"] >= 1
        for i, f in enumerate(frames):
            assert f["command"] == (13*i+7)%32
            assert f["response"] == (73*f["command"]+19)%128
            assert 0 < f["first_low"]-f["last_rise"] == f["response_clocks"] < 64
    return snapshots


def measure(row):
    stores, commits, releases, rejects = verify(row)
    snapshots = transactions(row, commits, releases)
    if row['name'].endswith('-age') and not rejects:
        from latency_age_oracle import verify_age
        verify_age(row)
    events, tx, batches = row["events"], row["tx"], row["batches"]
    service = row["service"]
    assert tx[0][0] == service
    freed = [t for t, _ in releases]
    ends = [i for _, i in releases]
    def backlog(t):
        k = bisect_right(freed, t)
        return bisect_right(commits, t) - (ends[k-1] if k else 0)
    high = max(backlog(t) for t in commits)
    recovery = []
    for a,b in row["windows"]:
        goal = backlog(a-1)
        drain = next((t-b for t in [b]+freed if t >= b and backlog(t) <= goal), None)
        recovery.append([goal, backlog(b), drain])
    accepted = [t for t,w in events if w is not None]
    lag = [t-accepted[i] for i,t in enumerate(commits)]
    lanes = {}
    for owner in (0,1,3):
        lane = [m for m in row["memory"] if m[0] == owner]
        if lane:
            wait = [g-r for _,r,g,*_ in lane]
            ret = [end-r for _,r,g,a,w,end in lane if not w]
            lanes[owner] = [len(lane), percentile(wait,99), max(wait), percentile(ret,99), max(ret)]
    demand = [r for s,r,g,a,w,end in row["memory"] if s == 0 and w and 32 <= a < 160]
    assert not row["memory"] or len(demand) == len(stores)
    # Separate wire payload time, metadata and host read lookahead.
    host = [g for s,r,g,a,w,end in row["memory"] if s == 3 and not w]
    reads = [x for x in tx if 0x8020 <= x[2] < 0x80a0]
    physical = sum(bisect_right(host,b)-bisect_right(host,a) for a,b,*_ in reads)
    span = sum(b-a for a,b,*_ in reads)
    meta = sum(b-a for a,b,addr,*_ in tx if addr in (0x80a0, 4, 16))
    summary = dict(run=row["name"], offered=len(events), rejects=len(rejects),
                   first_reject=events[rejects[0]][0] if rejects else None,
                   committed=len(commits), accepted=len(accepted),
                   returned=sum(len(x["words"]) for x in batches), released=row["cursors"][1],
                   peak=high, free=128-high, commit_max=max(lag), lanes=lanes,
                   recovery=recovery, transactions=len(tx), payload_tx=len(reads),
                   payload_clocks=span, metadata_clocks=meta, physical_payload=physical,
                   metadata_tx=sum(x[2] in (0x80a0, 4, 16) for x in tx),
                   host_reads=bisect_right(host,tx[-1][1]), polls=len(row["polls"]),
                   pins=row["pads"], fault=row["fault"], spi=row["spi"].get("active",row["spi"].get("passive",0)))
    if demand:
        summary.update(store_request_max=max(t-accepted[i] for i,t in enumerate(demand)),
                       store_wait_max=max(t-demand[i] for i,t in enumerate(stores)),
                       publish_max=max(t-stores[i] for i,t in enumerate(commits)))
    if "frames" in row["spi"]:
        values = [x["response_clocks"] for x in row["spi"]["frames"]]
        summary.update(response=[min(values),max(values)], setup=row["spi"]["setup_min"])
    if rejects:
        return summary
    delays, timeline, intervals, fills, polls, wrap, contiguous = [], [], [], [], [], [], []
    previous = ready = service
    for j,batch in enumerate(batches):
        i, size = batch["start"], len(batch["words"])
        eligible = commits[i+min(16 if row["name"].endswith("-small") else 48, len(events)-i)-1]
        if row["name"].endswith("-age"):
            seen = next(t for t,c,_ in snapshots if c > i)
            eligible = min(eligible, seen+2400)
            assert batch["minimum"] == (1 if batch["poll"] >= seen+2400 else min(48, len(events)-i))
        own = [x for x in reads if batch["poll"] <= x[0] < batch["delivered"]]
        assert own and sum((len(x[3])//2-4)//2 for x in own) == size
        first, last = own[0][0], own[-1][1]
        if size == 48:
            (wrap if len(own)>1 else contiguous).append(last-first)
            if j:
                intervals.append(batch["confirmed"]-ready)
        delivered = batch["delivered"]
        fills.append(max(0, eligible-max(ready,commits[i])))
        polls.append(max(0, batch["poll"]-max(ready,eligible)))
        for k in range(i,i+size):
            times = [accepted[k], stores[k], commits[k]]
            for t in (previous,ready,eligible,batch["poll"],first,last,delivered):
                times.append(max(times[-1], t))
            delays.append(delivered-accepted[k])
            timeline.append([b-a for a,b in zip(times,times[1:])])
            assert sum(timeline[-1]) == delays[-1]
        previous, ready = delivered, batch["confirmed"]
    idx = delays.index(max(delays))
    n = len(delays)
    summary.update(p50=median(delays),p95=percentile(delays,95),p99=percentile(delays,99),
                   worst=max(delays), slow=idx, stages=timeline[idx],
                   bps=round(n*50000000/(previous-accepted[0])),
                   service_bps=round(n*50000000/(ready-service)),
                   clocks_per_byte=round((ready-service)/n,3),
                   tx_per_byte=round(len(tx)/n,4), drain=ready-accepted[-1],
                   interval=[min(intervals),max(intervals)] if intervals else [],
                   split=[len(wrap),sum(wrap)], contiguous=[len(contiguous),sum(contiguous)],
                   fill_max=max(fills), ready_poll_max=max(polls),
                   ack_max=max(b["confirmed"]-b["accepted"] for b in batches),
                   backlog=[backlog(b["confirmed"]) for b in batches])
    return summary


def load(path):
    xml = ElementTree.parse(path.with_name("results.xml"))
    assert xml.find(".//property[@name='random_seed']").get("value") == "4194304"
    assert len(xml.findall(".//testcase")) == 1 and not any(
        xml.findall(".//"+tag) for tag in ("failure","skipped","error"))
    return json.loads(path.read_text())


if __name__ == "__main__":
    for arg in sys.argv[1:]:
        path = Path(arg)
        row = load(path)
        metrics = measure(row)
        metrics["sha256"] = sha256(path.read_bytes()).hexdigest()
        print(json.dumps(metrics))
