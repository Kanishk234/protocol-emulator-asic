"""Draw layout.png and print the area table of document 3.

Registers and latches carry their block in the name of the net they drive. Logic and buffers take the block
that most of their neighbours belong to, so the areas are estimates, good to about one percent of the total.

    python layout.py tt_um_tripwire.def sg13cmos5l_stdcell_typ_1p20V_25C.lib RM_IHPSG13_1P_512x16_c2_bm_bist.lef

The DEF is runs/wokwi/56-openroad-fillinsertion/tt_um_tripwire.def in the logs of the official gds run.
Needs Pillow.
"""
import collections
import pathlib
import re
import sys

from PIL import Image, ImageDraw, ImageFont

D, LIB, MACRO = sys.argv[1:]
ROW = 3.78                                  # cell height in um
size = {m[1]: (float(m[2]) / ROW, ROW)
        for m in re.finditer(r'cell\s*\(\s*"?(\w+)"?\s*\)\s*\{.*?area\s*:\s*([\d.]+)', open(LIB).read(), re.S)}
size["sg13cmos5l_antennanp"] = (1.44, ROW)
m = None
for line in open(MACRO):
    t = line.split()
    if t[:1] == ["MACRO"]:
        m = t[1]
    elif t[:1] == ["SIZE"] and m:
        size[m] = (float(t[1]), float(t[3]))
def block(n):
    n=n.replace('\\','')
    if 'u_sram' in n: return 'SRAM'
    r=re.search(r'g_lane\[(\d)\]',n)
    if r: return ('Lane %s, rule store' if re.search(r'u_slots|slots\[|kk\[',n) else 'Lane %s, logic')%r[1]
    r=re.search(r'g_unit\[(\d)\]',n)
    if r:
        if 'u_prod' in n: return 'Channels'
        if 'g_bs' in n: return 'U0, bit sync'
        return 'U%s'%r[1]
    if 'u_fab' in n or 'port_state' in n or 'p_tok' in n or '_prod' in n: return 'Channels'
    if 'u_host' in n or 'u_spi' in n: return 'Host'
    if 'u_pins' in n: return 'Pin routing'
    return None
txt=open(D).read()
comp={}
c=txt[txt.index('COMPONENTS'):txt.index('END COMPONENTS')]
for r in re.finditer(r'- (\S+) (\S+)[^;]*?(?:PLACED|FIXED) \( (-?\d+) (-?\d+) \) (\w+)',c):
    if not re.search('fill|decap|tap|FILLER',r[2],re.I) or 'sram' in r[1]: comp[r[1]]=(r[2],int(r[3])/1000,int(r[4])/1000,r[5])
nets=[]
n=txt[txt.index('\nNETS'):txt.index('END NETS')]
for s in n.split('\n    - ')[1:] if '\n    - ' in n else re.split(r'\n\s*- ',n)[1:]:
    name=s.split()[0]; pins=re.findall(r'\( (\S+) (\S+) \)',s.split('+ ROUTED')[0].split('+ USE')[0])
    nets.append((name,[(i,p) for i,p in pins if i!='PIN' and i in comp]))
label={}
for i in comp:
    b=block(i)
    if b: label[i]=b
seq=re.compile('df|dl|sdf|latch',re.I)
for name,pins in nets:
    b=block(name)
    if not b: continue
    for i,p in pins:
        if p in('Q','Q_N','GCLK') : label[i]=b
fixed=set(label)
print('cells',len(comp),'labelled',len(label))
adj=collections.defaultdict(list)
for k,(name,pins) in enumerate(nets):
    if 2<=len(pins)<=40 and not re.search('clk|rst',name):
        for i,_ in pins: adj[i].append(k)
drv={k:[i for i,p in pins if p in('X','Y','Q','Q_N','Z')] for k,(_,pins) in enumerate(nets)}
for it in range(60):
    new={}
    for i in comp:
        if i in fixed: continue
        v=collections.Counter()
        for k in adj[i]:
            pins=nets[k][1]
            for j,_ in pins:
                if j!=i and j in label: v[label[j]]+=1/(len(pins)-1)
        if v: new[i]=v.most_common(1)[0][0]
    ch=sum(label.get(i)!=b for i,b in new.items()); label.update(new)
    if ch<20: break
print('iterations',it,'unlabelled',len(comp)-len(label))
area=collections.Counter(); cnt=collections.Counter()
out=[]
for i,(t,x,y,o) in comp.items():
    w,h=size[t]
    if o in('E','W','FE','FW','R90','R270'): w,h=h,w
    b=label.get(i) or ('Clock tree and reset' if 'clk' in i else 'Other')
    area[b]+=w*h; cnt[b]+=1; out.append((b,x,y,w,h))
tot=sum(area.values())
for b,a in area.most_common(): print(f'{b:24s}{cnt[b]:7d}{a:11.0f}{100*a/tot:6.1f}%')
print('total',round(tot), 'die',1724.16*710.64)

S, W, H = 1.7, 1724.16, 710.64
C = {'Lane 0': '#0072B2', 'Lane 1': '#56B4E9', 'U0': '#D55E00', 'U0, bit sync': '#F0A030', 'U1': '#009E73', 'U2': '#5CC9A0',
     'U3': '#00664B', 'Channels': '#CC79A7', 'Host': '#6B4C9A', 'SRAM': '#9A9A9A', 'Other': '#C9C9C9'}
LABELS = {'Lane 0': (300, 322), 'Lane 1': (803, 175), 'U0': (1439, 342), 'U0, bit sync': (1272, 121), 'U1': (1044, 389), 'U2': (1071, 610),
          'U3': (181, 549), 'Channels': (703, 476), 'Host': (529, 623), 'SRAM': (129, 135), 'Free': (1600, 75)}
im = Image.new('RGB', (int(W * S), int(H * S)), 'white')
d = ImageDraw.Draw(im)
for b, x, y, w, h in out:
    k = b.split(',')[0] if b.startswith('Lane') else b if b in C else 'Other'
    d.rectangle([x * S, (H - y - h) * S, (x + w) * S - 1, (H - y) * S - 1], fill=C[k])
d.rectangle([0, 0, im.width - 1, im.height - 1], outline='black', width=3)
font = ImageFont.load_default(size=52)
for k, (x, y) in LABELS.items():
    box = d.textbbox((x * S, (H - y) * S), k, font=font, anchor='mm')
    d.rectangle([box[0] - 12, box[1] - 10, box[2] + 12, box[3] + 10], fill='white', outline='black', width=2)
    d.text((x * S, (H - y) * S), k, font=font, anchor='mm', fill='black')
im.quantize(32).save(pathlib.Path(__file__).with_name('layout.png'), optimize=True)
