"""8E1 reference framing: one start, eight data, even parity, one stop bit."""


def frame(byte,parity_error=False,stop_error=False):
    parity=byte.bit_count()&1
    return byte<<1 | (parity^parity_error)<<9 | (not stop_error)<<10


def encode(data,period,bad_parity=(),bad_stop=()):
    levels=[];t=0.0
    def bit(value):
        nonlocal t
        end=round(t+period);levels.extend([int(value)]*(end-round(t)));t+=period
    for _ in range(4):bit(1)
    for i,byte in enumerate(data):
        raw=frame(byte,i in bad_parity,i in bad_stop)
        for k in range(11):bit(raw>>k&1)
        if i in bad_stop:bit(1)
    for _ in range(4):bit(1)
    return levels


def decode(levels,period):
    frames=[];i=1
    while i<len(levels):
        if levels[i-1] and not levels[i]:
            sample=lambda k:i+round((k+0.5)*period)
            if sample(10)>=len(levels):break
            raw=sum(levels[sample(k)]<<k for k in range(11))
            byte=raw>>1&255
            frames.append((byte,bool(raw>>10&1),((raw>>9&1)+byte.bit_count())%2==0))
            i=sample(10)
        i+=1
    return frames
