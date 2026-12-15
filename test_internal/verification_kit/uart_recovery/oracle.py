"""Protocol/fabric contract: independent of simulator, peer, RTL and outputs."""
PIN="8d2a95c3ae624690077c06562ee2ba42d78a7b0b"
TREE="c657c98848beaa93804d342a75cbf05d654f9a96"
SEED=4194311
N=2400
BITS=50
PAYLOAD=(0xa5,0x00,0xff,0x5a)
# 4 idle bit cells / 4 UART 8N1 frames / 4 idle. Falling-edge ReadOnly sample n
# sees intents for the following rising edge. The registered effect is seen at n+1.
WORDS=(0x34a,0x200,0x3fe,0x2b4)
OFFERS=(677,1177,1677,2177)
# (first ready after second load, clear pulses, delivered indices, take clocks,
#  rejected offer clocks, interval of observed sticky register [lo,hi))
CASES={
 "nominal": (1178,(),(0,1,2,3),(678,1178,1678,2178),(),(0,0)),
 "before": (1676,(),(0,1,2,3),(678,1676,1678,2178),(),(0,0)),
 "same": (1677,(1677,1710),(0,1,3),(678,1677,2178),(1677,),(1678,1711)),
 "after": (1689,(2200,),(0,1,3),(678,1689,2178),(1677,),(1678,2201)),
}
FIELDS="line live rst_n we sub_en sub_ready clr_overrun clr_late late overrun rx_offer offer_word rx_reject rx_ld rx_tok native_load p_valid p_seq p_tok free port_en port_tap port_sel port_accept port_avail port_head port_last port_dropped sub_take".split()
def wire(n):
 b=n//50-4
 return ((WORDS[b//10]>>(b%10))&1) if 0<=b<40 else 1
def require(test,key):
 if not test: raise ValueError(key)
def grade(name,rows):
 release,clears,indices,takes,loss,sticky=CASES[name]
 require(type(rows) is list and len(rows)==N,"length")
 offers=dict(zip(OFFERS,WORDS))
 loads={OFFERS[k]:WORDS[k] for k in indices}
 replies={n:WORDS[k] for n,k in zip(takes,indices)}
 for n,row in enumerate(rows):
  require(type(row) is list and len(row)==len(FIELDS) and all(type(x) is int and x>=0 for x in row),"format")
  r=dict(zip(FIELDS,row))
  prior=[v for i,v in loads.items() if i<n]
  nt=sum(i<n for i in takes)
  occupied=len(prior)-nt
  require(occupied in (0,1),"oracle occupancy")
  expect=dict(live=1,rst_n=1,we=0,sub_en=1,sub_ready=int(not 1178<=n<release),
       clr_overrun=int(n in clears),clr_late=0,late=0,overrun=int(sticky[0]<=n<sticky[1]),
       rx_offer=int(n in offers),rx_reject=int(n in loss),rx_ld=int(n in loads),
       native_load=int(n in loads),p_valid=int(bool(prior)),p_seq=len(prior)%2,p_tok=prior[-1] if prior else 0,
       free=1-occupied,port_en=1,port_tap=0,port_sel=0,port_accept=1,
       port_avail=occupied,port_last=nt%2,port_dropped=0,sub_take=int(n in replies))
  if n in offers: expect["offer_word"]=offers[n]
  if n in loads: expect["rx_tok"]=loads[n]
  if occupied: expect["port_head"]=prior[-1]
  if n in replies: expect["port_head"]=replies[n]
  require(r["line"]&1==wire(n),f"{name}@{n}:line")
  for k,v in expect.items():require(r[k]==v,f"{name}@{n}:{k}")
 return {"offered":4,"loaded":len(loads),"taken":len(replies),"taken_bytes":[PAYLOAD[k] for k in indices],
  "takes":list(takes),"rejected_bytes":[PAYLOAD[OFFERS.index(i)] for i in loss],
  "sticky_seen_clocks":sticky[1]-sticky[0],"second_load_to_take":takes[1]-1177}
