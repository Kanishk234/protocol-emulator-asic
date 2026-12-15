"""Read-only trace replay from native signal observations, timed raw wave and upstream oracle."""
import xml.etree.ElementTree as E
from pathlib import Path as P
import json,re,math
import oracle as O
from oracle import require as must
def unique(pairs):
    d=dict(pairs);must(len(d)==len(pairs),"duplicate");return d
def wave(file,data):
    header,body=file.read_text("ascii").split("$enddefinitions",1)
    must(re.search(r"\$timescale\s+1\s*ps\s+\$end",header),"timescale")
    scope=[];ids={}
    for line in header.splitlines():
        p=line.strip().split()
        if not p:continue
        if p[0]=="$scope":scope.append(p[2])
        if p[0]=="$upscope":scope.pop()
        if p[0]=="$var" and scope==["tb_pin"] and p[4] in ["clk",*O.FIELDS]:
            must(p[4] not in ids,"duplicate signal")
            ids[p[4]]=p[3]
    codes=[ids[x] for x in ["clk",*O.FIELDS]]
    samples={d["start_ps"]+n*20000:[0,*r] for d in data.values() for n,r in enumerate(d["rows"])}
    must(len(samples)==9600,"collision")
    state={};tick=-1
    def flush():
        if tick in samples:
            must([int(state[x],2) for x in codes]==samples.pop(tick),f"VCD mismatch at {tick}")
    for line in body.splitlines():
        s=line.strip()
        if not s or s[0]=="$":continue
        if s[0]=="#":
            flush()
            must(int(s[1:])>tick,"VCD nonmonotonic")
            tick=int(s[1:])
        elif s[0] in "bB":
            val,key=s[1:].split();state[key]=val
        elif s[0] in "10xzXZ":state[s[1:]]=s[0]
    flush();must(not samples,"incomplete waveform")
def check(which,sim,version):
    path=P(which)
    must((path/"exit").read_text()=="0\n","exit")
    raw=(path/"run.log").read_text()
    for phrase in (f"Running on {sim} version {version}","Initialized cocotb v2.0.1",f"supplied seed {O.SEED}","TESTS=4 PASS=4 FAIL=0 SKIP=0"):
        must(raw.count(phrase)==1,phrase)
    suite=E.parse(path/"results.xml").getroot()
    cases=list(suite.iter("testcase"))
    must([(c.get("classname"),c.get("name")) for c in cases]==[("observe","receive/case="+name) for name in O.CASES],"identity")
    must([c.get("value") for c in suite.iter("property") if c.get("name")=="random_seed"]==[str(O.SEED)],"seed")
    must(not any(x.tag in ("failure","error","skipped") for x in suite.iter()),"red")
    must(all(math.isclose(float(c.get("sim_time_ns")),48570,abs_tol=1e-6) and not len(c) for c in cases),"JUnit duration or child")
    must(set(path.glob("case_*.json"))=={path/("case_"+n+".json") for n in O.CASES},"capture inventory")
    report={};data={}
    for i,name in enumerate(O.CASES):
        d=json.loads((path/f"case_{name}.json").read_text(),object_pairs_hook=unique)
        must(type(d["start_ps"]) is int and d["start_ps"]==590000+i*48570001,"start_ps")
        must(d["name"]==name and d["fields"]==O.FIELDS,"field")
        must((d["python"],d["cocotb"],d["simulator"],d["version"])==("3.11.18","2.0.1",sim,version),"runtime")
        report[name]=O.grade(name,d["rows"]);data[name]=d
    wave(path/"tb_pin.fst",data)
    return report,data
def validate(out):
    report,a=check(out/"icarus","Icarus Verilog","12.0 (stable)")
    r,b=check(out/"verilator","Verilator","5.049 devel")
    must(r==report and all(a[n]["rows"]==b[n]["rows"] and a[n]["start_ps"]==b[n]["start_ps"] for n in O.CASES),"backend disagreement")
    controls=[]
    for case,t,k in [("same",1677,"offer_word"),("same",1677,"rx_reject"),("same",1677,"native_load"),
                     ("same",1678,"overrun"),("same",1711,"overrun"),("before",1676,"sub_take"),
                     ("before",1677,"free"),("after",2178,"port_head"),("after",2178,"overrun"),
                     ("after",2201,"overrun"),("after",1678,"port_dropped"),("nominal",200,"line")]:
        rows=a[case]["rows"].copy()
        rows[t]=rows[t].copy()
        rows[t][O.FIELDS.index(k)]^=1
        try:O.grade(case,rows)
        except ValueError as err:
            must(str(err)==f"{case}@{t}:{k}","wrong rejection");controls.append(str(err))
        else:raise ValueError("control accepted")
    return dict(cases=report,controls_rejected=controls,matched_clocks_per_backend=9600,
                observed_fields=O.FIELDS,clock_hz=50000000,bit_period_clocks=50)
